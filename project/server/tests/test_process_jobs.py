"""P4-03: dispatch, KPI and compare jobs end to end through the worker (core/api/conventions)."""
import json

import pytest
from starlette.testclient import TestClient

from city_db import store_test_city
from fixture_data import test_city as city, test_city_expected as expected
from sct import jobs, processes, scenarios_store
from sct.api.app import app
from sct.worker import state as W
from test_kpis import as_expected, fixture_kpi_base


def loader(conn, v):
    s = W.load_state(conn, v)
    s.kpi = fixture_kpi_base()
    return s


@pytest.fixture
def town(db_url, db):
    processes.STATE = W.StateCache(loader)
    v, seg_ids = store_test_city(db, city())
    yield TestClient(app), db, v, seg_ids
    processes.STATE = None


def run(client, db, process, inputs):
    """Submit over HTTP, let the worker take it, read status and result over HTTP."""
    r = client.post(f"/api/v1/processes/{process}/execution", json={"inputs": inputs})
    assert r.status_code == 201, r.text
    job_id = r.json()["job_id"]
    assert jobs.run_next(db)
    st = client.get(f"/api/v1/jobs/{job_id}").json()
    return st, client.get(f"/api/v1/jobs/{job_id}/results")


def test_rule1_the_three_processes_are_listed(town):
    client, *_ = town
    ids = {p["id"] for p in client.get("/api/v1/processes", params={"f": "json"}).json()["processes"]}
    assert {"dispatch", "kpis", "compare", "coverage"} <= ids


def test_dispatch_job_matches_the_test_town(town):
    client, db, v, _ = town
    exp = expected()["scenarios"]["incident_then_coverage"]
    st, r = run(client, db, "dispatch", {"scenario": exp["scenario"]})
    assert st["status"] == "done" and st["progress"] == 1
    body = r.json()
    assert body["data_version"] == v and body["cached"] is False                  # rule 4
    d, want = body["dispatches"][0], exp["dispatch"][0]
    assert d["incident"] == 0 and d["location"] == exp["scenario"]["incidents"][0]["location"]
    for svc in ("ambulance", "fire"):
        got = d[svc]
        assert [{k: a[k] for k in ("station", "crews", "arrival_s")} for a in got["assigned"]] == want[svc]["assigned"]
        assert (got["first_arrival_s"], got["full_arrival_s"], got["missing"]) == \
            (want[svc]["first_arrival_s"], want[svc]["full_arrival_s"], want[svc]["missing"])
        assert all(isinstance(x, int) for a in got["assigned"] for x in a["route"])
        # scenarios/view rules 1-2: every route also comes as a line from the station to the incident
        for a in (*got["assigned"], *got["stations"]):
            if a["route"]:
                assert len(a["line"]) >= 2 and all(len(c) == 2 for c in a["line"])
    st_loc = {s["id"]: s["location"] for s in body["stations"]}
    a0 = d["fire"]["assigned"][0] if d["fire"]["assigned"] else d["ambulance"]["assigned"][0]
    start = st_loc[a0["station"]]
    assert abs(a0["line"][0][0] - start[0]) + abs(a0["line"][0][1] - start[1]) < 0.01      # starts near its station
    free = {s["id"]: s["crews_free"] for s in body["stations"]}
    assert {k: free[k] for k in want["free_crews_after"]} == want["free_crews_after"]
    _, again = run(client, db, "dispatch", {"scenario": exp["scenario"]})
    assert again.json()["cached"] is True                                       # core/stack rule 7


def test_kpis_job_matches_the_test_town(town):
    client, db, v, _ = town
    exp = expected()["scenarios"]["rush_hour"]
    st, r = run(client, db, "kpis", {"scenario": exp["scenario"], "data_version": v})
    body = r.json()
    assert st["status"] == "done" and body["data_version"] == v
    assert body["kpis"]["headline"] == {"ambulance": "reached_8", "fire": "reached_10"}
    got = as_expected(body["kpis"])
    for svc in ("ambulance", "fire"):
        for key in ("reached_8", "reached_15") if svc == "ambulance" else ("reached_10", "buildings_10"):
            assert got["city"][svc][key] == pytest.approx(exp["kpis"]["city"][svc][key], abs=1e-3)
    assert set(body["kpis"]["districts"]) == {"1", "2"}
    json.dumps(body)


def test_kpis_job_of_a_saved_scenario(town):
    client, db, v, _ = town
    saved = scenarios_store.save(db, {"name": "rush", "scenario": expected()["scenarios"]["rush_hour"]["scenario"]})
    st, r = run(client, db, "kpis", {"scenario_id": saved["id"]})
    assert st["status"] == "done" and r.json()["data_version"] == saved["data_version"]


def test_kpis_job_names_districts_and_compares_with_a_baseline(town):
    """kpis/logic rule 7: KPIs with their difference from a baseline the user picks."""
    client, db, v, seg_ids = town
    a = {"time": "2026-12-14T08:00:00+02:00", "weather": "clear",
         "works": [{"segment": seg_ids["n00-n01"], "state": "full"}]}
    st, r = run(client, db, "kpis", {"scenario": a, "baseline": "rush_hour"})
    body = r.json()
    assert st["status"] == "done", st
    assert set(body["district_names"]) <= set(body["kpis"]["districts"])     # the test town stores no district names
    assert all(set(n) == {"bg", "en"} for n in body["district_names"].values())
    b = body["baseline"]
    assert b["name"] == "rush_hour" and b["scenario"]["weather"] == "clear"
    head = b["kpis"]["city"]["ambulance"]["reached_8"]
    assert head["a"] == body["kpis"]["city"]["ambulance"]["reached_8"]
    assert head["diff"] == pytest.approx(head["a"] - head["b"], abs=0.11)
    assert head["better"] in ("better", "worse", "same")
    # the same scenario as its own baseline: no difference anywhere
    same = dict(a, works=[])
    st, r = run(client, db, "kpis", {"scenario": same, "baseline": same})
    assert r.json()["baseline"]["kpis"]["city"]["fire"]["reached_10"]["better"] == "same"
    st, r = run(client, db, "kpis", {"scenario": a, "baseline": "yesterday"})
    assert st["status"] == "failed" and st["error"]["code"] == "invalid_input"


def test_compare_job_with_the_twin_and_with_two_saved_scenarios(town):
    client, db, v, seg_ids = town
    a = {"time": "2026-12-14T08:00:00+02:00", "weather": "clear",
         "works": [{"segment": seg_ids["n00-n01"], "state": "full"}]}
    st, r = run(client, db, "compare", {"a": {"scenario": a}, "b": "twin"})
    body = r.json()
    assert st["status"] == "done", st
    assert body["data_version"] == v and body["data_version_a"] == v and body["data_version_b"] == v
    assert body["scenario_b"]["time"] == a["time"] and body["scenario_b"]["works"] == []          # compare rule 3
    reach = body["kpis"]["city"]["ambulance"]["reached_8"]
    assert {"a", "b", "diff", "better"} <= set(reach)
    sa = scenarios_store.save(db, {"name": "A", "scenario": a})
    sb = scenarios_store.save(db, {"name": "B", "scenario": {**a, "works": []}})
    _, r2 = run(client, db, "compare", {"a": {"scenario_id": sa["id"]}, "b": {"scenario_id": sb["id"]}})
    assert r2.json()["kpis"] == body["kpis"]
    st3, r3 = run(client, db, "compare", {"a": {"scenario": a}, "b": {"reference": "snow"}})   # compare rule 5
    assert st3["status"] == "done", st3
    assert r3.json()["scenario_b"]["weather"] == "snow" and r3.json()["scenario_b"]["time"].endswith("08:00:00+02:00")
    st4, _ = run(client, db, "compare", {"a": {"scenario": a}, "b": {"reference": "lava"}})
    assert st4["status"] == "failed" and st4["error"]["code"] == "invalid_compare_side"


def test_rule6_errors_of_the_jobs(town):
    client, db, *_ = town
    st, r = run(client, db, "compare", {"a": {"scenario": {"time": "2026-12-14T08:00:00+02:00"}}, "b": "twin"})
    assert st["status"] == "failed" and st["error"]["code"] == "nothing_to_compare"
    assert r.status_code == 422 and r.json()["message_key"] == "error.nothing_to_compare"
    st, _ = run(client, db, "kpis", {"scenario": {"weather": "lava"}})
    assert st["status"] == "failed" and set(st["error"]) == {"code", "message_key", "params"}
    st, _ = run(client, db, "compare", {"a": {"scenario_id": "nope"}, "b": "twin"})
    assert st["status"] == "failed" and st["error"]["code"] == "scenario_not_found"


def test_latest_edit_only_cancels_unshared_work(town):
    _, db, _, _ = town
    def submit(tab, seq, weather):
        return jobs.submit(db, "coverage", {"scenario": {"weather": weather}}, tab, seq)["job_id"]
    a = submit("a", 1, "clear")
    assert a == submit("b", 1, "clear")
    job = jobs.claim(db)
    assert jobs.status(db, a)["progress"] > 0
    b = submit("a", 2, "rain")
    assert jobs.status(db, a)["status"] == "running"
    assert b == submit("b", 2, "rain")
    jobs.run(db, job)
    assert jobs.status(db, a)["error"]["code"] == "superseded"
    assert submit("a", 1, "snow") == b
    assert jobs.claim(db)["id"] == b
    assert jobs.claim(db) is None


def test_inspect_location_and_station(town):
    client, db, v, _ = town
    station = processes.STATE.get(db, v).stations[0]
    st, r = run(client, db, "inspect", {"scenario": {"weather": "clear"},
                 "location": [station["lon"], station["lat"]], "station": station["id"]})
    assert st["status"] == "done"
    body = r.json()
    assert set(body["time_s"]) == {"ambulance", "fire"}
    assert body["nodes"] > 0 and body["free"] == station["crews_total"]
    assert body["night"] >= 0 and body["day"] >= 0
    st, _ = run(client, db, "inspect", {"location": [400, 0]})
    assert st["error"]["code"] == "invalid_location"
