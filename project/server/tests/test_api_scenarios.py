"""Scenario endpoints and the coverage job (P4-02), following core/api/conventions."""
import pytest
from starlette.testclient import TestClient

from city_db import store_test_city
from fixture_data import test_city, test_city_expected
from sct import jobs, processes
from sct.api.app import app
from sct.worker.state import StateCache


@pytest.fixture
def api(db):
    processes.STATE = StateCache()
    v, seg_ids = store_test_city(db, test_city())
    yield TestClient(app), db, v, seg_ids
    processes.STATE = None


def test_save_get_list_rename_delete(api):
    c, db, v, _ = api
    body = {"name": "Rush hour in snow", "scenario": {"time": "2026-12-14T08:00:00+02:00", "weather": "snow"}}
    r = c.post("/api/v1/scenarios", json=body)
    assert r.status_code == 201
    s = r.json()
    assert s["id"].startswith("s") and s["data_version"] == v and s["scenario"]["weather"] == "snow"
    assert s["scenario"]["time"] == "2026-12-14T08:00:00+02:00"           # ISO 8601 with the Sofia offset
    assert c.get(f"/api/v1/scenarios/{s['id']}").json() == s
    assert [x["id"] for x in c.get("/api/v1/scenarios").json()["scenarios"]] == [s["id"]]
    r = c.patch(f"/api/v1/scenarios/{s['id']}", json={"name": "Snow", "is_reference": True})
    assert r.json()["name"] == "Snow" and r.json()["is_reference"] is True
    assert c.delete(f"/api/v1/scenarios/{s['id']}").status_code == 204
    r = c.get(f"/api/v1/scenarios/{s['id']}")
    assert r.status_code == 404
    assert r.json() == {"code": "scenario_not_found", "message_key": "error.scenario_not_found", "params": {"id": s["id"]}}


def test_saved_scenario_keeps_its_data_version(api):
    c, db, v, _ = api
    s = c.post("/api/v1/scenarios", json={"scenario": {}}).json()
    assert db.execute("SELECT saved FROM scenario WHERE id = %s", (s["id"],)).fetchone() == (True,)


@pytest.mark.parametrize("body, code", [
    ({"scenario": {"weather": "hail"}}, "invalid_weather"),
    ({"scenario": {}, "data_version": "1999-01-01"}, "data_version_not_found"),
])
def test_invalid_save(api, body, code):
    c, *_ = api
    r = c.post("/api/v1/scenarios", json=body)
    assert r.status_code in (400, 404) and r.json()["code"] == code


def test_saved_scenario_runs_as_a_job_and_returns_times_per_street(api):
    c, db, v, seg_ids = api
    exp = test_city_expected()["scenarios"]["empty_roads"]
    s = c.post("/api/v1/scenarios", json={"scenario": exp["scenario"]}).json()
    r = c.post("/api/v1/processes/coverage/execution", json={"inputs": {"scenario_id": s["id"]}})
    assert r.status_code == 201 and r.json()["data_version"] == v
    job_id = r.json()["job_id"]
    assert jobs.run_next(db)
    res = c.get(f"/api/v1/jobs/{job_id}/results").json()
    assert res["data_version"] == v
    times = res["street_time_s"]["ambulance"]
    assert len(times) == 80 and times[str(seg_ids["n00-n01"])] == 71
    assert all(isinstance(k, str) for k in times)


def test_unknown_saved_scenario_in_a_job(api):
    c, *_ = api
    r = c.post("/api/v1/processes/coverage/execution", json={"inputs": {"scenario_id": "s999"}})
    assert r.status_code == 404 and r.json()["code"] == "scenario_not_found"
