"""kpis/logic rules 1-7 and the example (P3-01)."""
import numpy as np
import pytest

from fixture_data import test_city as city, test_city_expected as expected
from sct.logic import kpis as K
from sct.parameters import defaults

P = defaults()
L, CUT = P["limit_s"], P["cutoff"]
INF = np.inf


def test_example_three_points():
    t = np.array([300.0, 720.0, INF])                  # 5 min, 12 min, unreachable
    w = np.array([100.0, 50.0, 10.0])
    a = K.service("ambulance", t, w, L, CUT)
    assert a["reached_8"] == pytest.approx(62.5)
    assert a["avg_time_s"] / 60 == pytest.approx(9.375)          # 9.4 min
    assert K.rounded({"x": a})["x"]["avg_time_s"] == 563           # whole seconds, half up
    assert a["reached_15"] == pytest.approx(93.75)
    assert a["p90_time_s"] == 720


def test_rule2_over_cutoff_counts_as_cutoff_and_not_reached():
    t, w = np.array([3000.0, INF]), np.array([1.0, 1.0])
    a = K.service("ambulance", t, w, {**L, "ambulance_long": 3600}, CUT)
    assert a["reached_60"] == 0                                    # 3000 s is over the 40 min cutoff
    assert a["avg_time_s"] == CUT and a["p90_time_s"] == CUT


def test_fire_weights_by_residents_and_counts_buildings():
    f = K.service("fire", np.array([500.0, 700.0]), np.array([3.0, 1.0]), L, CUT, np.array([100.0, 900.0, INF]))
    assert f["reached_10"] == pytest.approx(75) and f["buildings_10"] == pytest.approx(100 / 3)


def test_white_spot_needs_both_services_late():
    amb = np.array([600.0, 100.0, INF])
    fire = np.array([700.0, 700.0, 100.0])
    assert K.white_spot(amb, fire, np.array([5.0, 7.0, 11.0]), L, CUT) == 5


def test_rule3_headline_and_rule4_no_combined_score():
    k = K.by_area(np.array([1.0]), np.array([1.0]), np.ones(1), np.ones(1), [1], np.array([1.0]), [1], L, CUT, [1])
    assert k["headline"] == {"ambulance": "reached_8", "fire": "reached_10"}
    assert set(k["city"]) == {"ambulance", "fire", "white_spot_people", "people_present", "residents"}


def test_rule5_names_follow_the_limit():
    lim = {"ambulance": 600, "ambulance_long": 1200, "fire": 450}
    k = K.kpis(np.array([1.0]), np.array([1.0]), np.ones(1), np.ones(1), np.array([1.0]), lim, CUT)
    assert {"reached_10", "reached_20"} <= set(k["ambulance"]) and {"reached_7.5", "buildings_7.5"} <= set(k["fire"])
    assert K.headline(lim) == {"ambulance": "reached_10", "fire": "reached_7.5"}


def test_rule6_rounding_only_in_the_output():
    k = {"reached_8": 62.45, "avg_time_s": 562.5, "white_spot_people": 99.5, "p90_time_s": None}
    assert K.rounded(k) == {"reached_8": 62.5, "avg_time_s": 563, "white_spot_people": 100, "p90_time_s": None}


def test_rule7_difference_from_a_baseline():
    a = {"city": {"ambulance": {"reached_8": 70.0}, "white_spot_people": 100}}
    b = {"city": {"ambulance": {"reached_8": 62.5}, "white_spot_people": 150}}
    assert K.difference(a, b) == {"city": {"ambulance": {"reached_8": 7.5}, "white_spot_people": -50}}
    assert K.difference({"x": 1}, {}) == {"x": None}


def test_district_without_people_has_no_percentages():
    k = K.by_area(np.array([1.0]), np.array([1.0]), np.ones(1), np.ones(1), [1], np.array([1.0]), [1], L, CUT, [1, 2])
    assert k["districts"][2]["ambulance"]["reached_8"] is None and k["districts"][2]["white_spot_people"] == 0


# ---- the test town: KPIs from a full run match expected.json --------------------------

def fixture_kpi_base():
    c = city()
    pts, b = c["population_points"], c["buildings"]
    return {"points": {"lon": np.array([q["geometry"][0] for q in pts]), "lat": np.array([q["geometry"][1] for q in pts]),
                       "residents": np.array([q["residents"] for q in pts], dtype=float),
                       "day_ratio": np.array([[q["day_ratio"]] * 12 for q in pts]),
                       "district": np.array([q["district"] for q in pts])},
            "buildings": {"lon": np.array([q["geometry"][0] for q in b]), "lat": np.array([q["geometry"][1] for q in b]),
                          "district": np.array([q["district"] for q in b])},
            "districts": [d["id"] for d in c["districts"]]}


def as_expected(k: dict) -> dict:
    """Ours in % → the fixture's shares 0-1."""
    out = {}
    for key, v in k.items():
        if isinstance(v, dict):
            out[str(key)] = as_expected(v)
        elif key.startswith(("reached_", "buildings_")) and v is not None:
            out[key] = v / 100
        else:
            out[key] = v
    return out


@pytest.mark.parametrize("name", ["empty_roads", "rush_hour", "incident_then_coverage"])
def test_full_run_on_the_test_town_matches_expected(db, name):
    from city_db import store_test_city
    from sct import compute, scenario as S
    from sct.worker.state import load_state
    v, _ = store_test_city(db, city())
    state = load_state(db, v)
    state.kpi = fixture_kpi_base()
    exp = expected()["scenarios"][name]
    s = S.parse(exp["scenario"])
    r = compute.run(db, state, s)
    raw = compute.kpis(db, state, r, s, rounded=False)
    got = as_expected({"city": raw["city"], "districts": raw["districts"]})
    want = exp["kpis"]
    for area in ["city", "1", "2"]:
        g = got["city"] if area == "city" else got["districts"][area]
        w = want["city"] if area == "city" else want["districts"][area]
        for svc in ("ambulance", "fire"):
            for key, val in w[svc].items():
                assert g[svc][key] == pytest.approx(val, abs=1e-3), (area, svc, key)
        for key in ("white_spot_people", "people_present", "residents"):
            assert g[key] == pytest.approx(w[key], abs=1e-3), (area, key)
    out = compute.kpis(db, state, r, s)                         # rule 6
    assert out["city"]["ambulance"]["avg_time_s"] == int(np.floor(raw["city"]["ambulance"]["avg_time_s"] + .5))


def test_added_people_count_in_the_kpis(db):
    """future-district/data: added population points are used like real ones."""
    from city_db import store_test_city
    from sct import compute, scenario as S
    from sct.worker.state import load_state
    from test_future_district import lonlat
    v, _ = store_test_city(db, city())
    state = load_state(db, v)
    state.kpi = fixture_kpi_base()
    s = S.parse({"weather": "clear", "additions": [
        {"kind": "building", "location": lonlat(690400, 4723410), "building_type": "house", "residents": 50}]})
    base = compute.kpis(db, state, compute.run(db, state, S.parse({"weather": "clear"})), s, rounded=False)
    k = compute.kpis(db, state, compute.run(db, state, s), s, rounded=False)
    assert k["city"]["residents"] == base["city"]["residents"] + 50
