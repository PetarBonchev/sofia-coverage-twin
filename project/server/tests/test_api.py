"""core/api/conventions rules 1, 2, 4, 5, 6."""
from datetime import datetime, timezone

import pytest
from starlette.testclient import TestClient

from sct import jobs
from sct.api.app import app
from sct.db.versions import create_version, record_fetch


@pytest.fixture
def client(db_url):
    return TestClient(app)


def is_error(body, code):
    return body == {"code": code, "message_key": f"error.{code}", "params": body["params"]}


def test_rule5_job_runs_through_worker_with_status_and_progress(client, db):
    r = client.post("/api/v1/processes/sleep/execution", json={"inputs": {"steps": 4, "delay_s": 0}})
    assert r.status_code == 201
    job_id = r.json()["job_id"]
    assert client.get(f"/api/v1/jobs/{job_id}").json()["status"] == "queued"
    assert is_error(client.get(f"/api/v1/jobs/{job_id}/results").json(), "job_not_done")

    seen = []
    job = jobs.claim(db)
    assert client.get(f"/api/v1/jobs/{job_id}").json()["status"] == "running"
    real_run = jobs.REGISTRY["sleep"].run

    def spy(inputs, ctx):
        def report(p):
            ctx_report(p)
            seen.append(client.get(f"/api/v1/jobs/{job_id}").json()["progress"])
        ctx_report = ctx.report
        ctx.report = report
        return real_run(inputs, ctx)

    jobs.REGISTRY["sleep"].run = spy
    try:
        jobs.run(db, job)
    finally:
        jobs.REGISTRY["sleep"].run = real_run
    assert seen == [0.25, 0.5, 0.75, 1.0]
    s = client.get(f"/api/v1/jobs/{job_id}").json()
    assert s["status"] == "done" and s["progress"] == 1
    assert client.get(f"/api/v1/jobs/{job_id}/results").json() == {"data_version": None, "steps": 4}


def test_rule5_failed_job_reports_error_format(client, db):
    job_id = client.post("/api/v1/processes/sleep/execution", json={"inputs": {"steps": 3, "delay_s": 0, "fail_at": 1}}).json()["job_id"]
    assert jobs.run_next(db)
    s = client.get(f"/api/v1/jobs/{job_id}").json()
    assert s["status"] == "failed"
    assert s["error"] == {"code": "sleep_failed", "message_key": "error.sleep_failed", "params": {"step": 1}}
    r = client.get(f"/api/v1/jobs/{job_id}/results")
    assert r.status_code == 422 and r.json()["code"] == "sleep_failed"


def test_rule4_data_version_is_repeated(client, db):
    f = record_fetch(db, "osm", datetime(2026, 12, 7, tzinfo=timezone.utc))
    create_version(db, f, datetime(2026, 12, 7).date())
    db.commit()
    r = client.post("/api/v1/processes/sleep/execution", json={"inputs": {"steps": 1, "delay_s": 0, "data_version": "2026-12-07"}})
    assert r.json()["data_version"] == "2026-12-07"
    jobs.run_next(db)
    assert client.get(f"/api/v1/jobs/{r.json()['job_id']}/results").json()["data_version"] == "2026-12-07"
    r = client.post("/api/v1/processes/sleep/execution", json={"inputs": {"data_version": "not-a-version"}})
    assert r.status_code == 404 and is_error(r.json(), "data_version_not_found")


def test_rule6_unknown_ids_return_the_error_format(client):
    r = client.get("/api/v1/jobs/nope")
    assert r.status_code == 404
    assert r.json() == {"code": "job_not_found", "message_key": "error.job_not_found", "params": {"id": "nope"}}
    r = client.post("/api/v1/processes/nope/execution", json={})
    assert r.status_code == 404 and r.json()["params"] == {"id": "nope"}
    r = client.get("/api/v1/collections/nope")  # from pygeoapi, converted
    assert r.status_code == 404 and set(r.json()) == {"code", "message_key", "params"}
    r = client.get("/api/v1/no/such/path")
    assert r.status_code == 404 and is_error(r.json(), "not_found")


def test_rule1_pygeoapi_lists_processes_under_v1(client):
    r = client.get("/api/v1/processes", params={"f": "json"})
    assert r.status_code == 200
    assert "sleep" in [p["id"] for p in r.json()["processes"]]


def test_rule2_bad_json_is_an_error(client):
    r = client.post("/api/v1/processes/sleep/execution", content=b"{", headers={"content-type": "application/json"})
    assert r.status_code == 400 and is_error(r.json(), "invalid_json")
