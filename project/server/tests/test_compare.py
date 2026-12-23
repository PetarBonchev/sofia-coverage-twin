"""compare/logic rules 1-6 and the example (P3-02)."""
from datetime import datetime

import numpy as np
import pytest

from fixture_data import test_city as city, test_city_expected as expected
from sct import compare as C, scenario as S
from test_kpis import fixture_kpi_base

SOFIA = S.SOFIA


def test_example_reached_8_worse():
    t = C.kpi_table({"reached_8": 21.3}, {"reached_8": 23.0})
    assert t["reached_8"] == {"a": 21.3, "b": 23.0, "diff": -1.7, "better": "worse"}


def test_rule6_lower_is_better_for_times_and_white_spots():
    t = C.kpi_table({"avg_time_s": 300.0, "white_spot_people": 90.0, "reached_10": 80.0, "residents": 5.0},
                    {"avg_time_s": 320.0, "white_spot_people": 90.0, "reached_10": 79.0, "residents": 4.0})
    assert t["avg_time_s"] == {"a": 300, "b": 320, "diff": -20, "better": "better"}
    assert t["white_spot_people"]["better"] == "same"
    assert t["reached_10"]["better"] == "better"
    assert t["residents"]["better"] is None
    assert C.kpi_table({"x": {"reached_8": None}}, {"x": {"reached_8": 5.0}})["x"]["reached_8"]["diff"] is None


def test_rule3_twin_keeps_time_and_weather_only():
    a = S.parse({"time": "2027-01-15T08:00:00+02:00", "weather": "snow", "holiday": True,
                 "works": [{"segment": 1, "state": "full"}], "incidents": [{"location": [23.3, 42.7], "fire": 1}],
                 "parameters": {"cutoff": 1800}})
    b = C.twin(a)
    assert (b.time, b.weather, b.holiday) == (a.time, "snow", True)
    assert (b.works, b.stations, b.additions, b.incidents, b.parameters) == ([], [], [], [], {})


def test_rule4_nothing_to_compare():
    with pytest.raises(S.ScenarioError) as e:
        C.twin(S.parse({"weather": "snow"}))
    assert e.value.code == "nothing_to_compare"


@pytest.mark.parametrize("now, want", [
    (datetime(2026, 12, 11, 15, 0, tzinfo=SOFIA), datetime(2026, 12, 14, 8, 0, tzinfo=SOFIA)),   # Fri → Mon
    (datetime(2026, 12, 14, 7, 0, tzinfo=SOFIA), datetime(2026, 12, 14, 8, 0, tzinfo=SOFIA)),    # Mon early
    (datetime(2026, 12, 14, 8, 0, tzinfo=SOFIA), datetime(2026, 12, 15, 8, 0, tzinfo=SOFIA)),    # Mon at 08:00
])
def test_rule5_next_weekday_8(now, want):
    assert C.next_weekday_8(now) == want


def test_rule5_reference_scenarios():
    refs = C.reference_scenarios(datetime(2026, 12, 11, 15, 30, tzinfo=SOFIA))
    assert set(refs) == {"empty_roads", "now", "rush_hour", "snow"}
    sc = {k: S.parse(v) for k, v in refs.items()}
    assert sc["now"].weather == "live" and sc["now"].hour == 15
    assert sc["snow"].weather == "snow" and sc["rush_hour"].weather == "clear"
    assert sc["empty_roads"].to_json() == S.parse(expected()["scenarios"]["empty_roads"]["scenario"]).to_json()


@pytest.fixture
def town(db):
    from city_db import store_test_city
    from sct.worker.state import load_state
    v, seg_ids = store_test_city(db, city())
    state = load_state(db, v)
    state.kpi = fixture_kpi_base()
    return db, state, seg_ids


def test_rule1_compare_incident_with_its_twin(town):
    db, state, _ = town
    a = S.parse(expected()["scenarios"]["incident_then_coverage"]["scenario"])      # the fire crew is busy
    out = C.compare(db, (state, a), (state, C.twin(a)))
    fire = out["kpis"]["city"]["fire"]
    assert fire["reached_10"]["a"] == 0 and fire["reached_10"]["better"] == "worse"
    assert out["kpis"]["districts"][1]["fire"]["reached_10"]["diff"] < 0
    assert out["headline"] == {"ambulance": "reached_8", "fire": "reached_10"}
    # every street is slower or the same for fire in A
    assert all(d is not None and d >= 0 for d in out["street_diff_s"]["fire"].values())
    assert max(out["street_diff_s"]["fire"].values()) > 0
    assert set(out["point_diff_s"]["ambulance"]) == {str(i) for i in range(9)}
    # white spots: people who entered them add up to the KPI difference
    ws = out["white_spots"]
    diff = out["kpis"]["city"]["white_spot_people"]["diff"]
    assert ws["entered_people"] - ws["left_people"] == pytest.approx(diff, abs=len(ws["entered"]) + len(ws["left"]))
    assert all(set(e) == {"id", "location", "people"} for e in ws["entered"] + ws["left"])


def test_points_entering_the_white_spots(town):
    db, state, _ = town
    a = S.parse({**expected()["scenarios"]["incident_then_coverage"]["scenario"],
                 "works": [{"segment": k, "state": "full"} for k in range(1, 81)]})   # every street closed
    out = C.compare(db, (state, a), (state, C.twin(a)))
    ws = out["white_spots"]
    assert ws["entered"] and ws["left"] == []
    assert ws["entered_people"] == pytest.approx(out["kpis"]["city"]["white_spot_people"]["diff"], abs=len(ws["entered"]))


@pytest.mark.parametrize("people, before, after, shown", [
    (3, 500, 400, 0),          # three people: not a finding
    (80, 484, 478, 0),         # over the limit by 4 s, now under it by 2: the same time
    (80, 500, 400, 1),
])
def test_rule5_small_white_spot_changes_are_left_out(people, before, after, shown):
    def q(t):
        return {"id": ["1"], "lon": [23.3], "lat": [42.7], "present": [float(people)],
                "time": {"ambulance": np.array([float(t)]), "fire": np.array([900.0])}}
    p = {"limit_s": {"ambulance": 480, "fire": 600}, "cutoff": 2400}
    ws = C.white_spot_changes(q(after), q(before), p, p)
    assert (len(ws["left"]), ws["left_people"]) == (shown, people * shown)
    assert ws["entered"] == []


def test_compare_with_an_addition_marks_new_streets(town):
    from test_future_district import lonlat
    db, state, _ = town
    a = S.parse({"weather": "clear", "additions": [
        {"kind": "road", "road_type": "residential", "line": [lonlat(690850, 4723300), lonlat(691100, 4723300)]}]})
    out = C.compare(db, (state, a), (state, C.twin(a)))
    new = [k for k in out["street_diff_s"]["ambulance"] if int(k) < 0]
    assert new and all(out["street_diff_s"]["ambulance"][k] is None for k in new)
