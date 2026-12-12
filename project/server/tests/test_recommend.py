"""recommend/logic rules 1-3 and 6: the optimiser (P3-03)."""
import itertools

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from fixture_data import test_city as city
from sct import compute, recommend as RC, scenario as S
from test_future_district import lonlat
from test_kpis import fixture_kpi_base


def cov(rows: list[list[int]], n: int) -> csr_matrix:
    m = np.zeros((len(rows), n), bool)
    for i, r in enumerate(rows):
        m[i, r] = True
    return csr_matrix(m)


# ---- rule 3: optimal, on cases known by hand ----------------------------------------

def test_rule3_optimum_where_greedy_fails():
    # X={0,1}, Y={2,3}, Z={1,2,4}; weights 4,4,4,4,1. Greedy: Z (9) then X (+4) = 13. Optimum: X + Y = 16.
    w = np.array([4, 4, 4, 4, 1.0])
    sol = RC.solve(cov([[0, 1], [2, 3], [1, 2, 4]], 5), w, k=2)
    assert sorted(sol.chosen) == [0, 1] and sol.covered_weight == 16 and sol.optimal


def test_add_keeps_what_existing_stations_reach():
    # the existing station reaches 0 and 1: then Y={2,3} is the best single addition, not X
    w = np.array([5, 5, 1, 1.0])
    sol = RC.solve(cov([[0, 1], [2, 3]], 4), w, k=1, existing=cov([[0, 1]], 4))
    assert sol.chosen == [1] and sol.covered_weight == 12


def test_move_takes_the_weakest_station_to_the_best_point():
    # stations A reaches {0} (w 1), B reaches {1} (w 10); ideal X reaches {2, 3} (w 6 + 6)
    w = np.array([1, 10, 6, 6.0])
    sol = RC.solve(cov([[2, 3]], 4), w, k=1, existing=cov([[0], [1]], 4), movable=np.array([True, True]), mode="move")
    assert sol.removed == [0] and sol.chosen == [0] and sol.covered_weight == 22


def test_move_only_stations_with_a_free_crew():
    w = np.array([1, 10, 6.0])
    sol = RC.solve(cov([[2]], 3), w, k=1, existing=cov([[0], [1]], 3), movable=np.array([False, True]), mode="move")
    assert sol.removed == [1] and sol.covered_weight == 7      # B is the only one that can move
    with pytest.raises(RC.RecommendError):
        RC.solve(cov([[2]], 3), w, k=2, existing=cov([[0], [1]], 3), movable=np.array([False, True]), mode="move")


def test_redesign_places_from_scratch():
    w = np.array([1, 10, 6, 6.0])
    sol = RC.solve(cov([[0], [1], [2, 3]], 4), w, k=2, existing=None, mode="redesign")
    assert sorted(sol.chosen) == [1, 2] and sol.covered_weight == 22


# ---- rules 1-2: on the test town, against brute force with the full model ------------

LIMIT = {"limit_s": {"ambulance": 150}}            # short, so one station reaches only part of the town


@pytest.fixture
def town(db):
    from city_db import store_test_city
    from sct.worker.state import load_state
    v, _ = store_test_city(db, city())
    f = db.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
    # rule 1: ideal points; here one on every node of the town
    for i, n in enumerate(city()["nodes"]):
        db.execute("INSERT INTO data.ideal_point (data_version, id, geom, fetch_id) "
                   "VALUES (%s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)", (v, i + 1, *n["geometry"], f))
    db.commit()
    state = load_state(db, v)
    state.kpi = fixture_kpi_base()
    return db, state


def headline_with(db, state, s, adds):
    sc = S.parse({**s.to_json(), "stations": [{"action": "add", "service": "ambulance", "location": a, "crews": 1}
                                              for a in adds]})
    k = compute.kpis(db, state, compute.run(db, state, sc), sc, rounded=False)
    return k["city"]["ambulance"][k["headline"]["ambulance"]]


def test_rules_1_2_3_add_two_matches_brute_force(town):
    db, state = town
    s = S.parse({"weather": "clear", "time": "2026-12-14T08:00:00+02:00", "parameters": LIMIT})
    out = RC.recommend(db, state, s, "ambulance", "add", k=2)
    ideal = [n["geometry"] for n in city()["nodes"]]
    best = max(headline_with(db, state, s, list(pair)) for pair in itertools.combinations(ideal, 2))
    got = headline_with(db, state, s, [st["location"] for st in out["stations"]])
    assert got == pytest.approx(best)
    assert len(out["stations"]) == 2 and out["optimal"]
    assert out["after"][out["headline"]] == pytest.approx(round(best, 1), abs=0.051)
    assert out["after"][out["headline"]] > out["before"][out["headline"]]
    assert out["optimiser_value"] == pytest.approx(round(best, 1), abs=0.051)      # its model agrees


def test_rule6_the_other_service_is_not_changed(town):
    db, state = town
    s = S.parse({"weather": "clear", "time": "2026-12-14T08:00:00+02:00", "parameters": LIMIT})
    out = RC.recommend(db, state, s, "ambulance", "add", k=1)
    after = S.parse(out["scenario_after"])
    assert all(c.service == "ambulance" for c in after.stations)
    b = compute.kpis(db, state, compute.run(db, state, s), s)
    a = compute.kpis(db, state, compute.run(db, state, after), after)
    assert a["city"]["fire"] == b["city"]["fire"]


def test_move_mode_moves_the_station(town):
    db, state = town
    s = S.parse({"weather": "clear", "time": "2026-12-14T08:00:00+02:00", "parameters": LIMIT})
    out = RC.recommend(db, state, s, "ambulance", "move", k=1)
    assert out["stations"][0]["moves"] == "a1"
    ideal = [n["geometry"] for n in city()["nodes"]]
    def moved(loc):
        sc = S.parse({**s.to_json(), "stations": [{"action": "move", "id": "a1", "location": loc}]})
        k = compute.kpis(db, state, compute.run(db, state, sc), sc, rounded=False)
        return k["city"]["ambulance"][k["headline"]["ambulance"]]
    assert moved(out["stations"][0]["location"]) == pytest.approx(max(moved(loc) for loc in ideal))


# ---- rules 4-5: real spots (P3-04) ------------------------------------------------------

def add_spot(db, v, sid, x, y, kind="parking", area=5000.0):
    f = db.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
    db.execute("INSERT INTO data.real_spot (data_version, id, kind, area_m2, geom, fetch_id) "
               "VALUES (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)", (v, sid, kind, area, *lonlat(x, y), f))
    db.commit()


def test_rule4_spots_replace_the_ideal_point_in_turn_and_are_sorted(town):
    from test_future_district import TO_METRIC
    db, state = town
    s = S.parse({"weather": "clear", "time": "2026-12-14T08:00:00+02:00", "parameters": LIMIT})
    out = RC.recommend(db, state, s, "ambulance", "add", k=1)
    x, y = TO_METRIC.transform(*out["stations"][0]["location"])
    v = state.data_version
    add_spot(db, v, "far", x + 1500, y)                         # outside spot_radius
    add_spot(db, v, "small", x + 50, y, area=10)                # too small for a station
    for name, dx in (("a", 100), ("b", 300), ("c", 600), ("d", 900)):
        add_spot(db, v, name, x + dx, y)
    out = RC.with_spots(db, state, s, out)
    sp = out["stations"][0]["spots"]
    assert [q["id"] for q in sp] != [] and {q["id"] for q in sp} == {"a", "b", "c"}     # the 3 nearest usable ones
    assert [q["distance_m"] for q in sorted(sp, key=lambda q: q["distance_m"])] == [100, 300, 600]
    gains = [q["gain"] for q in sp]
    assert gains == sorted(gains, reverse=True)                  # best first
    # a spot's gain: the headline with the station there, minus without it (the full model)
    without = headline_with(db, state, s, [])
    there = headline_with(db, state, s, [sp[0]["location"]])
    assert sp[0]["gain"] == pytest.approx(round(there - without, 1), abs=0.051)
    assert out["stations"][0]["no_spot"] is False
    assert out["after_spots"][out["headline"]] == pytest.approx(round(there, 1), abs=0.051)


def test_rule5_no_spot_within_the_radius_is_reported(town):
    db, state = town
    s = S.parse({"weather": "clear", "time": "2026-12-14T08:00:00+02:00", "parameters": LIMIT})
    out = RC.with_spots(db, state, s, RC.recommend(db, state, s, "ambulance", "add", k=2))
    assert all(st["no_spot"] and st["spots"] == [] for st in out["stations"])
    assert out["after_spots"][out["headline"]] == out["after"][out["headline"]]       # the ideal points stay


# ---- rules 7-10: the explanation (P3-06) -------------------------------------------------------

def people_with(db, state, s, adds):
    sc = S.parse({**s.to_json(), "stations": [{"action": "add", "service": "ambulance", "location": a, "crews": 1}
                                              for a in adds]})
    k = compute.kpis(db, state, compute.run(db, state, sc), sc, rounded=False)
    return k["city"]["ambulance"][k["headline"]["ambulance"]] * k["city"]["people_present"] / 100, \
        k["city"]["white_spot_people"]


@pytest.fixture
def explained(town):
    db, state = town
    s = S.parse({"weather": "clear", "time": "2026-12-14T08:00:00+02:00", "parameters": LIMIT})
    out = RC.explain(db, state, s, RC.with_spots(db, state, s, RC.recommend(db, state, s, "ambulance", "add", k=2)))
    return db, state, s, out


def test_rule7_gain_per_station_most_first(explained):
    db, state, s, out = explained
    g = out["gain_order"]
    assert len(g) == 2 and g[0]["people"] >= g[1]["people"]
    p0, w0 = people_with(db, state, s, [])
    p2, w2 = people_with(db, state, s, [st["location"] for st in out["stations"]])
    assert sum(x["people"] for x in g) == pytest.approx(p2 - p0, abs=1)
    assert sum(x["white_spot_removed"] for x in g) == pytest.approx(w0 - w2, abs=1)
    first = out["stations"][g[0]["station"]]["location"]
    assert g[0]["people"] == pytest.approx(people_with(db, state, s, [first])[0] - p0, abs=1)


def test_rule8_runner_ups_instead_of_the_weakest(explained):
    db, state, s, out = explained
    ru = out["runner_ups"]
    chosen = {st["ideal_point"] for st in out["stations"]}
    assert 1 <= len(ru) <= 3 and not chosen & {r["ideal_point"] for r in ru}
    assert [r["people"] for r in ru] == sorted([r["people"] for r in ru], reverse=True)
    weak = next(st for st in out["stations"] if st["ideal_point"] == ru[0]["instead_of"])
    other = [st["location"] for st in out["stations"] if st is not weak]
    base = people_with(db, state, s, other)[0]
    assert ru[0]["people"] == pytest.approx(people_with(db, state, s, other + [ru[0]["location"]])[0] - base, abs=1)
    assert ru[0]["people"] <= ru[0]["instead_of_people"]              # the optimum is not beaten


def test_rule9_all_kpis_before_after_and_difference(explained):
    db, state, s, out = explained
    head = out["headline"]
    v = out["kpis"]["city"]["ambulance"][head]
    assert v["a"] == out["after"][head] and v["b"] == out["before"][head] and v["better"] == "better"
    assert set(out["kpis"]["districts"]) == set() or isinstance(out["kpis"]["districts"], dict)
    assert "fire" in out["kpis"]["city"] and out["kpis"]["city"]["fire"]["reached_10"]["diff"] == 0    # rule 6


def test_rule10_text_from_translation_keys(explained):
    import json
    from pathlib import Path
    db, state, s, out = explained
    en = json.loads((Path(__file__).parents[2] / "client" / "src" / "i18n" / "en.json").read_text(encoding="utf-8")) \
        if (Path(__file__).parents[2] / "client").exists() else None
    keys = [x["message_key"] for x in out["text"]["stations"]] + [out["text"]["summary"]["message_key"]]
    assert len(out["text"]["stations"]) == 2 and all(k.startswith("recommend.text.") for k in keys)
    p = out["text"]["stations"][0]["params"]
    assert {"people", "minutes", "white_spot_removed", "place"} <= set(p) and p["minutes"] == "2.5"
    sm = out["text"]["summary"]["params"]
    assert {"white_spot_cut_share", "t1_target_share", "t1_met"} <= set(sm)
    if en is not None:
        for k in keys:
            node = en
            for part in k.split("."):
                node = node[part]
            assert isinstance(node, str)
    assert "_model" not in out
    json.dumps(out)                                                   # the result is plain JSON
