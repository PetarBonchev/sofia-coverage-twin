"""Saved scenarios (scenarios/data; data-sync/data rule 4 keeps their data version)."""
from __future__ import annotations

import json

import psycopg
from psycopg.rows import dict_row

from sct import scenario as S
from sct.db.versions import newest_version
from sct.errors import ApiError


def _row(r: dict) -> dict:
    return {"id": r["id"], "name": r["name"], "data_version": r["data_version"], "scenario": r["body"],
            "is_reference": r["is_reference"], "created_at": r["created_at"].isoformat()}


def save(conn: psycopg.Connection, body: dict) -> dict:
    try:
        s = S.parse(body.get("scenario") or {})
    except S.ScenarioError as e:
        raise ApiError(400, e.code, e.params)
    v = body.get("data_version") or newest_version(conn)
    if v is None:
        raise ApiError(409, "no_data_version")
    if not conn.execute("SELECT 1 FROM data_version WHERE id = %s", (v,)).fetchone():
        raise ApiError(404, "data_version_not_found", {"id": v})
    name = body.get("name")
    if name is not None and not isinstance(name, str):
        raise ApiError(400, "invalid_name")
    with conn.cursor(row_factory=dict_row) as cur:
        r = cur.execute(
            "INSERT INTO scenario (id, data_version, saved, body, name, is_reference) "
            "VALUES ('s' || nextval('scenario_seq'), %s, true, %s, %s, %s) "
            "RETURNING id, name, data_version, body, is_reference, created_at",
            (v, json.dumps(s.to_json()), name, bool(body.get("is_reference", False)))).fetchone()
    conn.commit()
    return _row(r)


def get(conn: psycopg.Connection, sid: str) -> dict:
    with conn.cursor(row_factory=dict_row) as cur:
        r = cur.execute("SELECT id, name, data_version, body, is_reference, created_at FROM scenario "
                        "WHERE id = %s AND saved", (sid,)).fetchone()
    if r is None:
        raise ApiError(404, "scenario_not_found", {"id": sid})
    return _row(r)


def list_all(conn: psycopg.Connection) -> list[dict]:
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute("SELECT id, name, data_version, body, is_reference, created_at FROM scenario "
                           "WHERE saved ORDER BY created_at DESC, id DESC").fetchall()
    return [_row(r) for r in rows]


def delete(conn: psycopg.Connection, sid: str) -> None:
    get(conn, sid)
    conn.execute("DELETE FROM scenario WHERE id = %s", (sid,))
    conn.commit()


def update(conn: psycopg.Connection, sid: str, body: dict) -> dict:
    """Rename or mark as reference (compare/logic rule 5); the inputs never change."""
    get(conn, sid)
    if body.get("name") is not None and not isinstance(body["name"], str):
        raise ApiError(400, "invalid_name")
    if "name" in body:
        conn.execute("UPDATE scenario SET name = %s WHERE id = %s", (body["name"], sid))
    if "is_reference" in body:
        conn.execute("UPDATE scenario SET is_reference = %s WHERE id = %s", (bool(body["is_reference"]), sid))
    conn.commit()
    return get(conn, sid)
