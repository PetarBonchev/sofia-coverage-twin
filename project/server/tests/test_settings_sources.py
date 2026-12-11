"""Settings (base crews) and the Data sources screen (P6-13)."""
from datetime import date, datetime, timezone

import pytest
from starlette.testclient import TestClient

from city_db import store_test_city
from fixture_data import test_city, test_city_expected
from sct import data_status, jobs, processes
from sct.api.app import app
from sct.db.versions import record_fetch
from sct.worker.state import StateCache


@pytest.fixture
def city(db):
    processes.STATE = StateCache()
    v, seg_ids = store_test_city(db, test_city())
    yield TestClient(app), db, v, seg_ids
    processes.STATE = None


def test_stations_list_with_crews_and_check(city):
    c, db, v, _ = city
    r = c.get("/api/v1/stations").json()
    assert r["data_version"] == v
    by_id = {s["id"]: s for s in r["stations"]}
    assert by_id["a1"]["crews_total"] == by_id["a1"]["crews_list"]


def test_rule3_base_crews_set_in_settings(city):
    c, db, v, _ = city
    r = c.put("/api/v1/settings/crews/a1", json={"crews_total": 3})
    assert r.status_code == 200 and r.json()["crews_total"] == 3
    assert {s["id"]: s["crews_total"] for s in c.get("/api/v1/stations").json()["stations"]}["a1"] == 3
    r = c.put("/api/v1/settings/crews/a1", json={"crews_total": None})          # back to the list
    assert r.json()["crews_total"] == r.json()["crews_list"]


@pytest.mark.parametrize("sid, body, status, code", [
    ("zz", {"crews_total": 2}, 404, "station_not_found"),
    ("a1", {"crews_total": -1}, 400, "invalid_crews"),
    ("a1", {"crews_total": "2"}, 400, "invalid_crews"),
    ("a1", {}, 400, "invalid_crews"),
])
def test_invalid_crews(city, sid, body, status, code):
    c, *_ = city
    r = c.put(f"/api/v1/settings/crews/{sid}", json=body)
    assert r.status_code == status and r.json()["code"] == code


def test_base_crews_change_results_and_the_cache_key(city):
    c, db, v, _ = city
    exp = test_city_expected()["scenarios"]["incident_then_coverage"]

    def run():
        j = c.post("/api/v1/processes/coverage/execution", json={"inputs": {"scenario": exp["scenario"]}}).json()
        jobs.run_next(db)
        return c.get(f"/api/v1/jobs/{j['job_id']}/results").json()

    first = run()
    c.put("/api/v1/settings/crews/a1", json={"crews_total": 0})
    second = run()
    assert second["cached"] is False                                # not served from the old key
    assert second["street_time_s"]["ambulance"] != first["street_time_s"]["ambulance"]


def test_data_sources_screen(db):
    t = datetime(2026, 12, 11, 3, tzinfo=timezone.utc)
    record_fetch(db, "osm", t)
    record_fetch(db, "open_meteo", t)
    record_fetch(db, "open_meteo", datetime(2026, 12, 11, 9, tzinfo=timezone.utc), status="failed", error="timeout")
    db.commit()
    r = data_status.sources(db, now=datetime(2026, 12, 11, 10, tzinfo=timezone.utc))
    s = {x["source"]: x for x in r["sources"]}
    assert [x["source"] for x in r["sources"]] == ["osm", "station_list", "population", "districts", "congestion",
                                                   "open_meteo", "routes_api"]
    assert s["osm"]["status"] == "ok" and s["osm"]["age_s"] == 7 * 3600 and s["osm"]["interval_s"] == 7 * 86400
    assert s["open_meteo"]["status"] == "failed" and s["open_meteo"]["error"] == "timeout"
    assert s["open_meteo"]["stale"] is True                         # 7 h > 6 h
    assert s["population"]["interval_s"] is None and s["population"]["status"] == "never"
    assert s["congestion"]["status"] == "in_repo"
    assert r["keep_weeks"] == 8
    assert TestClient(app).get("/api/v1/data-sources").status_code == 200
