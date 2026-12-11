"""core/logic/travel-time: base-speed, intersections, segment-time,
time-of-day, weather, works (rules and examples)."""
from datetime import date

import numpy as np
import pytest

from fixture_data import test_city, test_city_expected
from sct.logic import graph as G
from sct.logic import travel_time as tt
from sct.parameters import defaults, resolve

P = defaults()


# ---------------------------------------------------------------- base-speed
@pytest.mark.parametrize("road, limit, want", [
    ("residential", None, 30),        # example 1
    ("residential", 50, 30),          # example 2: default is lower
    ("primary", 40, 40),              # example 3
    ("motorway", None, 100), ("trunk", None, 70), ("secondary", None, 45), ("tertiary", None, 40),
    ("service", None, 15), ("other", None, 25),
    ("living_street", None, 25),      # rule 4: not in the table → other
])
def test_base_speed(road, limit, want):
    assert tt.base_speed(road, limit, P) == want


# ---------------------------------------------------------------- intersections
@pytest.mark.parametrize("node, mode, want", [
    ("none", "emergency", 0), ("none", "car", 0),
    ("traffic_signals", "emergency", 5), ("traffic_signals", "car", 20),
    ("roundabout", "emergency", 6), ("signal_crossing", "emergency", 2), ("crossing", "emergency", 1),
    ("intersection", "emergency", 2),
])
def test_node_delay(node, mode, want):
    assert tt.node_delay(node, mode, P) == want


@pytest.mark.parametrize("node, want", [("traffic_signals", 20), ("roundabout", 8), ("signal_crossing", 10),
                                        ("crossing", 2), ("intersection", 4), ("none", 0)])
def test_car_node_delays_starting_values(node, want):
    assert tt.node_delay(node, "car", P) == want


def test_node_delay_left_open_is_an_error():
    p = {**P, "node_delay_s": {**P["node_delay_s"], "car": {**P["node_delay_s"]["car"], "roundabout": None}}}
    with pytest.raises(ValueError):
        tt.node_delay("roundabout", "car", p)


# ---------------------------------------------------------------- time-of-day
def test_time_of_day_example_formula():
    p = resolve({"city_congestion": {"mon": [0.5] * 24}, "road_weight": {"secondary": 1.0}})
    assert tt.time_of_day("mon", 8, "normal", "secondary", p) == pytest.approx(0.6667, abs=1e-4)


def test_time_of_day_holiday_uses_sunday():
    assert tt.time_of_day("holiday", 8, "normal", "primary", P) == tt.time_of_day("sun", 8, "normal", "primary", P)
    assert tt.time_of_day("holiday", 8, "normal", "primary", P) == pytest.approx(1 / (1 + 0.11 * 1.2))


def test_time_of_day_season_and_road_weight():
    # rush hour Thursday 17:00 (0.87), summer 0.68, primary 1.2
    assert tt.time_of_day("thu", 17, "summer", "primary", P) == pytest.approx(1 / (1 + 0.87 * 0.68 * 1.2))
    # unknown road type uses `other` weight 0.5
    assert tt.time_of_day("thu", 17, "normal", "living_street", P) == pytest.approx(1 / (1 + 0.87 * 0.5))


@pytest.mark.parametrize("d, want", [
    (date(2026, 7, 1), "summer"), (date(2026, 8, 31), "summer"), (date(2026, 9, 1), "normal"),
    (date(2026, 12, 24), "winter_holidays"), (date(2027, 1, 3), "winter_holidays"), (date(2027, 1, 4), "normal"),
])
def test_season_of(d, want):
    assert tt.season_of(d, P) == want


def test_day_type():
    assert tt.day_type(date(2026, 12, 14)) == "mon"
    assert tt.day_type(date(2026, 12, 14), holiday=True) == "holiday"


# ---------------------------------------------------------------- weather, works
def test_weather_factors():
    assert tt.weather_factor("clear", P) == 1.0
    assert [tt.weather_factor(c, P) for c in ("rain", "heavy_rain", "snow", "ice", "fog")] == [0.92, 0.85, 0.75, 0.70, 0.90]


def test_works():
    assert tt.works_factor("none", P) == 1.0
    assert tt.works_factor("partial", P) == 0.6
    assert tt.works_factor("full", P) is None        # example: closed


# ---------------------------------------------------------------- segment-time
def seg_p(tod_value, bonus):
    """Parameters where primary time_of_day equals `tod_value` on mon 08."""
    extra = (1 / tod_value - 1)
    return resolve({"city_congestion": {"mon": [extra] * 24}, "road_weight": {"primary": 1.0},
                    "emergency_bonus": bonus})


@pytest.mark.parametrize("bonus, want", [(1.0, 60), (1.5, 40), (3.0, 30)])
def test_segment_time_examples(bonus, want):
    # 500 m, base 50, overspeed 1.2, time_of_day 0.5, clear, no works, normal direction; end node `none`
    p = seg_p(0.5, bonus)
    t = tt.segment_time(500, "primary", None, False, "none", "mon", 8, "normal", "clear", "none", p)
    assert t == pytest.approx(want)


def test_segment_time_node_delay_contraflow_weather_works():
    p = seg_p(0.5, 1.0)
    base = tt.segment_time(500, "primary", None, False, "traffic_signals", "mon", 8, "normal", "clear", "none", p)
    assert base == pytest.approx(65)                                     # rule 8: + end node delay
    contra = tt.segment_time(500, "primary", None, True, "none", "mon", 8, "normal", "clear", "none", p)
    assert contra == pytest.approx(120)                                  # rule 7: × 0.5 speed
    snow = tt.segment_time(500, "primary", None, False, "none", "mon", 8, "normal", "snow", "none", p)
    assert snow == pytest.approx(60 / 0.75)
    partial = tt.segment_time(500, "primary", None, False, "none", "mon", 8, "normal", "clear", "partial", p)
    assert partial == pytest.approx(100)
    assert tt.segment_time(500, "primary", None, False, "none", "mon", 8, "normal", "clear", "full", p) is None


def test_segment_time_car_mode():
    p = seg_p(0.5, 1.7)
    # rule 10: no overspeed, no bonus → 50 × 0.5 = 25 km/h → 72 s, + car signal delay 20
    t = tt.segment_time(500, "primary", None, False, "traffic_signals", "mon", 8, "normal", "clear", "none", p, mode="car")
    assert t == pytest.approx(92)
    assert tt.segment_time(500, "primary", None, True, "none", "mon", 8, "normal", "clear", "none", p, mode="car") is None


def test_parameters_change_results_without_code_changes():
    # rule 9
    p = resolve({"overspeed": 1.0, "city_congestion": {"mon": [0.0] * 24}})
    assert tt.segment_time(500, "primary", None, False, "none", "mon", 8, "normal", "clear", "none", p) == pytest.approx(36)


# ---------------------------------------------------------------- whole graph
@pytest.mark.parametrize("scenario, congestion", [("empty_roads", 0.0), ("rush_hour", None)])
def test_test_city_segment_times(scenario, congestion):
    city, exp = test_city(), test_city_expected()["scenarios"][scenario]
    g = G.from_test_city(city)
    p = resolve(exp["scenario"].get("parameters"))
    times = tt.segment_times(g, tt.Conditions("mon", 8), p)
    want = np.array([exp["segment_time_s"][s["id"]] for s in city["segments"]])
    assert times == pytest.approx(want, abs=1e-5)


def test_vector_matches_scalar_with_works_and_limits():
    city = test_city()
    g = G.from_test_city(city)
    g.speed_limit_kmh[3] = 20.0
    works = tt.expand_works(g, [(0, "full", "both"), (10, "partial", "one")])
    assert works == {0: "full", int(g.reverse[0]): "full", 10: "partial"}
    c = tt.Conditions("fri", 17, "summer", "rain", works)
    v = tt.segment_times(g, c, P)
    for i in range(g.n_segments):
        s = tt.segment_time(g.length_m[i], g.road_type[i], g.speed_limit_kmh[i], g.contraflow[i],
                            g.node_type[g.seg_to[i]], "fri", 17, "summer", "rain", works.get(i, "none"), P)
        assert (v[i] == np.inf) if s is None else v[i] == pytest.approx(s)
