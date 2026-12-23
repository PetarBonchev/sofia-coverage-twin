import pytest
import numpy as np
from sct import parameters, model_settings as model, compute, scenario as S
from sct.data import hospitals
from sct.station_settings import allocate
from test_process_jobs import town, run, loader


def test_settings_api_and_precedence(town):
    c, db, v, _ = town
    url = "/api/v1/settings/model"
    assert set(c.get(url).json()["values"]) == set(parameters.PARAMETERS)
    for patch in (
        {"walk_speed": -1},
        {"cutoff": 480},
        {"limit_s": {"fire": 9999}},
        {"degurba": {}},
        {"ambulance_call_hour_curve": [0] * 24},
        {"k": 1.2},
    ):
        assert c.put(url, json=patch).status_code == 400
    assert c.put(url, json={"walk_speed": 5, "limit_s": {"fire": 720}}).status_code == 200
    with model.scope(db):
        assert S.parse({}).params()["walk_speed"] == 5
        assert S.parse({"parameters": {"limit_s": {"fire": 600}}}).params()["limit_s"]["fire"] == 600
    assert run(c, db, "kpis", {})[1].json()["kpis"]["headline"]["fire"] == "reached_12"
    assert c.put(url, json={"limit_s": None}).json()["values"]["limit_s"]["fire"] == 600


def test_receivers_and_shifts(town):
    c, db, v, _ = town
    rows = hospitals.read_list()
    assert len(rows) >= 15 and 0.63 < sum(h["share"] or 0 for h in rows) < 0.68
    hospitals.store(db, v, rows, [], 300)
    body = c.get("/api/v1/hospitals").json()
    assert len(body["hospitals"]) == len(rows) == len(body["differences"])
    stations = [dict(id=str(i), service="ambulance", crews_total=2) for i in range(4)]
    assert list(allocate(stations, 30).values()) == [8, 8, 7, 7]


def test_fleet_repeatability_and_busy(town):
    c, db, v, _ = town
    state = loader(db, v)
    state.hospitals = [dict(id="h", location=[state.graph.node_lon[0], state.graph.node_lat[0]], share=None)]
    s = S.parse({"weather": "clear", "parameters": {"ambulance_snapshots": 30, "ambulance_crews_on_duty": 3}})
    r = compute.run(db, state, s)
    assert 0 < r.fleet.busy <= 0.95
    np.testing.assert_array_equal(r.fleet.draws, compute.run(db, state, s).fleet.draws)
    q = compute.points(db, state, r, s)
    k = compute.kpis(db, state, r, s, False, q)
    assert k["city"]["ambulance"]["reached_8"] == pytest.approx(
        np.average((q["samples"] <= 480).mean(axis=0), weights=q["present"]) * 100
    )


def test_incident_and_maps(town):
    from sct import areas

    c, db, v, _ = town
    state = loader(db, v)
    loc = [float(state.graph.node_lon[0]), float(state.graph.node_lat[0])]
    state.hospitals = [dict(id="h", location=loc, share=None)]
    s = S.parse(
        {
            "weather": "clear",
            "parameters": {"ambulance_snapshots": 20, "ambulance_crews_on_duty": 2},
            "incidents": [{"location": loc, "ambulance": 3}],
        }
    )
    r = compute.run(db, state, s)
    d = r.dispatches[0]["ambulance"]
    assert d["missing_chance"] == 1 and d["full_arrival_s"] is None
    assert 0 <= d["chance"] <= 1 and d["perimeter"] and d["assigned"]
    assert (r.fleet.draws == -1).all()
    grid = areas.grid(db, state, r)
    values = areas.decode(grid["chance_bps"]["ambulance"])
    assert set(values.tolist()) <= {0, areas.OUTSIDE}


def test_shares_prefer_nearby_sites():
    from sct.fleet import hospital_weights

    w = hospital_weights(np.array([[80, 220, 10, 20], [220, 80, 40, 5]]), [0.3, 0.3, None, None])
    np.testing.assert_allclose(w.sum(axis=1), 1)
    assert w[0, 0] > w[0, 1] and w[1, 0] < w[1, 1]
    assert w[0, 2] == pytest.approx(0.4) and w[1, 3] == pytest.approx(0.4)


def test_expected_recommend(town, monkeypatch):
    from sct import recommend

    c, db, v, _ = town
    state = loader(db, v)
    g = state.graph
    sites = [(i, float(x), float(y)) for i, (x, y) in enumerate(zip(g.node_lon, g.node_lat))][:6]
    state.hospitals = [dict(id="h", location=sites[0][1:], share=None)]
    monkeypatch.setattr(recommend, "_ideal_points", lambda *a: sites)
    s = S.parse({"weather": "clear", "parameters": {"ambulance_snapshots": 12, "ambulance_crews_on_duty": 2}})
    result = recommend.recommend(db, state, s, "ambulance", k=1)
    assert result["objective"] == "expected_people"
    assert result["optimiser_value"] == result["after"][result["headline"]]
    assert len(result["runner_ups"]) == 3
    assert all(x["people"] <= x["instead_of_people"] for x in result["runner_ups"])


def test_shift_matches_features_and_scenario_busy(town):
    c, db, v, _ = town
    hospitals.store(db, v, hospitals.read_list(), [], 300)
    assert c.put("/api/v1/settings/model", json={"ambulance_crews_on_duty": 5}).is_success
    rows = c.get("/api/v1/stations").json()["stations"]
    assert sum(r["crews_total"] for r in rows if r["service"] == "ambulance") == 5
    features = c.get("/api/v1/collections/stations/items?f=json&limit=100").json()["features"]
    assert {f["id"]: f["properties"]["crews_total"] for f in features} == {
        r["id"]: r["crews_total"] for r in rows
    }
    homes = [r for r in rows if r["service"] == "ambulance"]
    changes = [dict(action="set_crews", id=r["id"], crews=1, busy=1) for r in homes]
    state = loader(db, v)
    s = S.parse({"stations": changes, "parameters": {"ambulance_snapshots": 5}})
    r = compute.run(db, state, s)
    assert r.fleet.draws.shape == (5, 0)
    assert np.isinf(compute.points(db, state, r, s)["samples"]).all()


def test_daily_curve_and_cache(town):
    c, db, v, _ = town
    state = loader(db, v)
    state.hospitals = [dict(id="h", location=[state.graph.node_lon[0], state.graph.node_lat[0]], share=None)]
    patch = {"ambulance_call_hour_curve": [0.0] * 23 + [0.2], "ambulance_snapshots": 12}
    assert c.put("/api/v1/settings/model", json=patch).json()["values"]["ambulance_call_hour_curve"][-1] == 1
    with model.scope(db):
        s = S.parse({"time": "2026-12-14T08:00:00+02:00", "weather": "clear"})
        a = compute.run(db, state, s)
        b = compute.run(db, state, s)
        assert a.fleet.busy == 0
        assert np.all(a.fleet.draws < a.fleet.metrics["homes"])
        assert a.fleet.travel is b.fleet.travel
        assert all(x is y for x, y in zip(a.fleet.rows, b.fleet.rows))


def test_calibration_keeps_improvements_separate_from_settings(town, monkeypatch):
    from sct import fleet_checks as fc

    _, db, v, _ = town
    p = {k: parameters.defaults()[k] for k in fc.KEYS}
    monkeypatch.setattr(fc, "estimate", lambda *_: (p, lambda x: {"score": abs(x["hospital_share"] - 0.24)}))
    fit = fc.run(db, v, True)
    assert fit["history"][-1]["kept"]
    assert fit["score"] < fit["history"][-1]["baseline"]
    assert fc.run(db, v)["parameters"] == fit["parameters"]
    assert parameters.defaults(db)["hospital_share"] == 0.28
    assert fc.comparison(21.848, 22.6)["gap"] == -0.752
    assert fc.comparison(450, None)["gap"] is None


@pytest.mark.parametrize(
    "patch",
    [
        {"ambulance_snapshots": 0},
        {"ambulance_crews_on_duty": -1},
        {"ambulance_call_hour_curve": [0] * 24},
        {"hospital_share": 1.2},
    ],
)
def test_scenario_rejects_invalid_fleet_inputs(patch):
    with pytest.raises(S.ScenarioError):
        S.parse({"parameters": patch})


def test_a_district_leaves_the_other_crews_where_they_are(town):
    """ambulance-availability rule 5: two scenarios differ only by what was changed."""
    from types import SimpleNamespace
    from sct import fleet

    c, db, v, _ = town
    state = loader(db, v)
    state.hospitals = [dict(id="h", location=[state.graph.node_lon[0], state.graph.node_lat[0]], share=None)]
    s = S.parse({"weather": "clear", "parameters": {"ambulance_snapshots": 1000, "ambulance_crews_on_duty": 3}})
    # so many calls that hardly any crew gets back to its station: they stand where their last call was
    r = compute.run(db, state, s)
    r.params["ambulance_calls_per_year"] = 5e7
    points = compute.kpi_base(db, state)["points"]
    people = float(np.sum(points["residents"]))
    at = dict(lon=float(points["lon"][0]), lat=float(points["lat"][0]), day_ratio=[1.0] * 12)
    added = SimpleNamespace(population=[dict(at, residents=people * 0.05)])
    old, new = (fleet.simulate(state, state.graph, state.snapper, r.seg_time, r.params, s, r.stations, points, a, lambda x: None)
                for a in (None, added))
    where = lambda fl: np.where(fl.draws[..., None] < 0, -1, fl.locations[fl.draws])
    free = (old.draws >= 0) & (new.draws >= 0)
    same = (where(old) == where(new)).all(axis=-1)[free].mean()
    assert 0.9 < same < 1                      # only the district's own calls moved a crew
    assert new.metrics["address_weights"][-1] == pytest.approx(0.05 / 1.05, abs=0.03)
