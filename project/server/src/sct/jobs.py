"""Jobs on the job table (core/api/conventions rule 5)."""
from __future__ import annotations

import json
from datetime import date
import traceback
import uuid

import psycopg
from psycopg.rows import dict_row

from sct.db.versions import newest_version
from sct.errors import ApiError, ProcessError, error_body
from sct.processes import REGISTRY, Context


def submit(conn: psycopg.Connection, process_id: str, inputs: dict,
           viewer: str | None = None, revision: int = 0) -> dict:
    process = REGISTRY.get(process_id)
    if process is None:
        raise ApiError(404, "process_not_found", {"id": process_id})
    if "scenario_id" in inputs:
        # a saved scenario runs on its own data version
        from sct import scenarios_store
        saved = scenarios_store.get(conn, inputs["scenario_id"])
        inputs = {**{k: v for k, v in inputs.items() if k != "scenario_id"},
                  "scenario": saved["scenario"], "data_version": inputs.get("data_version", saved["data_version"]),
                  "scenario_id": saved["id"]}
    data_version = inputs.get("data_version")
    if data_version is not None:
        # a dated version that is gone is restored by the worker (data-sync/data rule 5)
        if not conn.execute("SELECT 1 FROM data_version WHERE id = %s", (data_version,)).fetchone():
            try:
                date.fromisoformat(data_version)
            except (TypeError, ValueError):
                raise ApiError(404, "data_version_not_found", {"id": data_version})
    elif process.needs_data:
        data_version = newest_version(conn)
        if data_version is None:
            raise ApiError(409, "no_data_version")
    interactive = process_id in {"coverage", "areas", "population", "dispatch", "additions",
                                 "kpis", "compare", "recommend", "inspect"}
    viewer = viewer if interactive else None
    if viewer is not None and (not isinstance(viewer, str) or not 1 <= len(viewer) <= 128
                               or not isinstance(revision, int) or not 0 <= revision < 2**63):
        raise ApiError(400, "invalid_input", {"field": "viewer"})
    body = json.dumps(inputs)
    match = old = None
    if interactive:
        # Serialize just the short find/subscribe transaction, never computation.
        conn.execute("SELECT pg_advisory_xact_lock(81002)")
        old = conn.execute("SELECT job_id, revision FROM job_viewer WHERE viewer=%s AND process=%s",
                           (viewer, process_id)).fetchone()
        if old and revision <= old[1]:
            return status(conn, old[0])
        match = conn.execute(
            "SELECT id FROM job WHERE status IN ('queued','running') AND process=%s "
            "AND data_version IS NOT DISTINCT FROM %s AND inputs=%s::jsonb FOR UPDATE",
            (process_id, data_version, body)).fetchone()
    job_id = match[0] if match else uuid.uuid4().hex
    if not match:
        conn.execute("INSERT INTO job (id, process, data_version, inputs, interactive) VALUES (%s,%s,%s,%s,%s)",
                     (job_id, process_id, data_version, body, viewer is not None))
    elif not viewer:
        conn.execute("UPDATE job SET interactive=false WHERE id=%s", (job_id,))
    if viewer:
        conn.execute("INSERT INTO job_viewer VALUES (%s,%s,%s,%s) ON CONFLICT (viewer, process) "
                     "DO UPDATE SET revision=excluded.revision, job_id=excluded.job_id",
                     (viewer, process_id, revision, job_id))
        if old and old[0] != job_id:
            conn.execute("UPDATE job SET status='failed', error=%s, updated_at=now() WHERE id=%s "
                         "AND interactive AND status IN ('queued','running') "
                         "AND NOT EXISTS (SELECT FROM job_viewer WHERE job_id=job.id)",
                         (json.dumps(error_body("superseded")), old[0]))
    conn.commit()
    return status(conn, job_id)


def get(conn: psycopg.Connection, job_id: str, include_result=True) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute(
            "SELECT id, process, status, progress, data_version, error"
            + (", result" if include_result else "") + " FROM job WHERE id = %s", (job_id,)
        ).fetchone()
    if row is None:
        raise ApiError(404, "job_not_found", {"id": job_id})
    return row


def status(conn: psycopg.Connection, job_id: str) -> dict:
    row = get(conn, job_id, False)
    out = {"job_id": row["id"], "process": row["process"], "status": row["status"],
           "progress": row["progress"], "data_version": row["data_version"]}
    if row["error"]:
        out["error"] = row["error"]
    return out


def result(conn: psycopg.Connection, job_id: str) -> dict:
    row = get(conn, job_id)
    if row["status"] == "failed":
        e = row["error"]
        raise ApiError(422, e["code"], e["params"])
    if row["status"] != "done":
        raise ApiError(409, "job_not_done", {"id": job_id, "status": row["status"]})
    return {"data_version": row["data_version"], **row["result"]}


def claim(conn: psycopg.Connection) -> dict | None:
    """Prioritize district previews, then take the oldest queued job and mark it running (safe with several workers)."""
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute(
            """
            UPDATE job SET status = 'running', progress = 0.03, updated_at = now()
            WHERE id = (SELECT id FROM job WHERE status = 'queued' ORDER BY (process='additions') DESC, created_at
                        FOR UPDATE SKIP LOCKED LIMIT 1)
            RETURNING id, process, data_version, inputs
            """
        ).fetchone()
    conn.commit()
    return row


def run(conn: psycopg.Connection, job: dict) -> None:
    """Run a claimed job to `done` or `failed`, reporting progress."""
    def report(p: float) -> None:
        updated = conn.execute("UPDATE job SET progress = greatest(progress,%s), updated_at = now() "
                               "WHERE id = %s AND status = 'running'",
                     (min(max(p, 0.0), 1.0), job["id"]))
        conn.commit()
        if not updated.rowcount:
            raise ProcessError("superseded")

    try:
        process = REGISTRY[job["process"]]
        notice = None
        if job["data_version"] is not None and process.needs_data:
            from sct.sync.pipeline import resolve
            used, notice = resolve(conn, job["data_version"])
            if used is None:
                raise ProcessError("no_data_version")
            if used != job["data_version"]:
                conn.execute("UPDATE job SET data_version = %s WHERE id = %s", (used, job["id"]))
                conn.commit()
                job = {**job, "data_version": used}
        # Leave room for grid generation, KPI evaluation and storage after routing.
        progress = (lambda p: report(0.08 + 0.72 * p)) if process.needs_data else report
        from sct.model_settings import scope
        with scope(conn):
            out = process.run(job["inputs"], Context(conn, job["data_version"], progress, job["id"]))
        if process.needs_data:
            report(0.95)
        if notice and isinstance(out, dict):
            out = {**out, "notice": notice}
        conn.execute("UPDATE job SET status = 'done', progress = 1, result = %s, updated_at = now() WHERE id = %s AND status = 'running'",
                     (json.dumps(out), job["id"]))
    except ProcessError as e:
        conn.rollback()
        _fail(conn, job["id"], error_body(e.code, e.params))
    except Exception:
        conn.rollback()
        traceback.print_exc()
        _fail(conn, job["id"], error_body("internal_error"))
    conn.commit()


def _fail(conn, job_id, body):
    conn.execute("UPDATE job SET status = 'failed', error = %s, updated_at = now() WHERE id = %s AND status = 'running'",
                 (json.dumps(body), job_id))


def run_next(conn: psycopg.Connection) -> bool:
    job = claim(conn)
    if job is None:
        return False
    run(conn, job)
    return True
