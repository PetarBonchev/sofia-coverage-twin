"""core/stack rules 6 (graph in memory per data version) and 7 (result cache)."""
from datetime import date

import pytest

from city_db import store_test_city
from fixture_data import test_city, test_city_expected
from sct import jobs, processes
from sct.worker import state as W


def test_graph_reloads_only_on_a_new_data_version():
    loaded = []
    cache = W.StateCache(lambda conn, v: loaded.append(v) or W.State(v, None, None, []))
    for v in ("2026-12-07", "2026-12-07", "2026-12-07", "2026-12-14", "2026-12-14"):
        assert cache.get(None, v).data_version == v
    assert loaded == ["2026-12-07", "2026-12-14"] and cache.loads == 2


def test_cached_returns_stored_result(db):
    from sct.db.versions import create_version, record_fetch
    from datetime import datetime, timezone
    v = create_version(db, record_fetch(db, "osm", datetime(2026, 12, 7, tzinfo=timezone.utc)), date(2026, 12, 7))
    calls = []
    first, hit1 = W.cached(db, "p", "k", v, lambda: calls.append(1) or {"x": 1})
    second, hit2 = W.cached(db, "p", "k", v, lambda: calls.append(1) or {"x": 2})
    assert (first, hit1, second, hit2, len(calls)) == ({"x": 1}, False, {"x": 1}, True, 1)
    other, hit3 = W.cached(db, "p", "k2", v, lambda: {"x": 3})
    assert other == {"x": 3} and not hit3


@pytest.fixture
def city(db):
    processes.STATE = W.StateCache()
    v, seg_ids = store_test_city(db, test_city())
    yield db, v, seg_ids
    processes.STATE = None


def run_job(db, inputs):
    out = jobs.submit(db, "coverage", inputs)
    assert jobs.run_next(db)
    return jobs.result(db, out["job_id"])


def test_coverage_job_twice_second_from_cache(city):
    db, v, seg_ids = city
    exp = test_city_expected()["scenarios"]["empty_roads"]
    inputs = {"data_version": v, "scenario": exp["scenario"]}
    a = run_job(db, inputs)
    b = run_job(db, inputs)
    assert a["cached"] is False and b["cached"] is True
    assert a["street_time_s"] == b["street_time_s"] and b["data_version"] == v
    assert processes.STATE.loads == 1
    # a street's time is its midpoint: n00→n01 is 22 s long; ambulance starts at n00 → 60 + 11
    sid = str(seg_ids["n00-n01"])
    assert a["street_time_s"]["ambulance"][sid] == 71
    # a changed scenario is computed again
    c = run_job(db, {"data_version": v, "scenario": {**exp["scenario"], "weather": "snow"}})
    assert c["cached"] is False and c["street_time_s"]["ambulance"][sid] > 71


def test_coverage_with_incident_makes_fire_unreachable(city):
    db, v, _ = city
    exp = test_city_expected()["scenarios"]["incident_then_coverage"]
    r = run_job(db, {"data_version": v, "scenario": exp["scenario"]})
    assert set(r["street_time_s"]["fire"].values()) == {None}
    assert None not in r["street_time_s"]["ambulance"].values()


def test_invalid_scenario_fails_the_job_with_its_code(city):
    db, v, _ = city
    out = jobs.submit(db, "coverage", {"data_version": v, "scenario": {"weather": "hail"}})
    jobs.run_next(db)
    s = jobs.status(db, out["job_id"])
    assert s["status"] == "failed" and s["error"]["code"] == "invalid_weather"


def test_data_version_is_part_of_cache_identity(db):
    from sct.worker.state import cached
    for v in ("2026-01-01", "2026-01-02"):
        db.execute("INSERT INTO data_version(id) VALUES (%s)", (v,))
        assert cached(db, "population_bands", "edges", v, lambda: {"v": v}) == ({"v": v}, False)
        assert cached(db, "population_bands", "edges", v, lambda: {}) == ({"v": v}, True)
