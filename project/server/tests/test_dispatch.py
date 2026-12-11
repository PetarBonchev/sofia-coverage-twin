"""core/logic/dispatch rules 1-7 and examples."""
import numpy as np
import pytest

from fixture_data import test_city, test_city_expected
from sct.logic import dispatch as D
from sct.logic import graph as G
from sct.logic import routing as R
from sct.logic import snapping as sn
from sct.logic import travel_time as tt
from sct.parameters import resolve


def T(station, time, free):
    return D.StationTime(station, time, [], free)


def test_example1_three_fire_crews_from_two_stations():
    d, taken = D.assign([T("A", 240, 2), T("B", 400, 1)], 3)
    assert [(a["station"], a["crews"]) for a in d.assigned] == [("A", 2), ("B", 1)]
    assert (d.first_arrival_s, d.full_arrival_s, d.missing) == (240, 400, 0)
    assert taken == {"A": 2, "B": 1}                 # rule 5: both now have 0 free


def test_example2_not_enough_crews():
    d, _ = D.assign([T("A", 240, 1)], 2)
    assert [(a["station"], a["crews"]) for a in d.assigned] == [("A", 1)]
    assert d.missing == 1 and d.full_arrival_s is None and d.first_arrival_s == 240


def test_rule3_ties_more_free_crews_then_smaller_id():
    d, _ = D.assign([T("B", 300, 1), T("C", 300, 2), T("A", 300, 1)], 4)
    assert [a["station"] for a in d.assigned] == ["C", "A", "B"]


def test_rule4_fastest_first_until_its_crews_run_out():
    d, _ = D.assign([T("slow", 500, 5), T("fast", 100, 1)], 2)
    assert [(a["station"], a["crews"]) for a in d.assigned] == [("fast", 1), ("slow", 1)]


def test_rule7_over_cutoff_or_unreachable_not_used_and_no_free_crews_skipped():
    d, _ = D.assign([T("far", None, 3), T("busy", 100, 0), T("ok", 200, 1)], 1)
    assert [a["station"] for a in d.assigned] == ["ok"]
    assert [s.station for s in d.stations] == ["far", "busy", "ok"]     # all shown for display


@pytest.fixture
def city():
    c, exp = test_city(), test_city_expected()["scenarios"]["incident_then_coverage"]
    g = G.from_test_city(c)
    p = resolve(exp["scenario"]["parameters"])
    seg_t = tt.segment_times(g, tt.Conditions("mon", 8), p)
    snapper = sn.Snapper(g)
    return c, exp, g, p, seg_t, snapper


def test_rules1_2_test_city_incident(city):
    c, exp, g, p, seg_t, snapper = city
    inc = exp["scenario"]["incidents"][0]
    target = snapper.snap(*inc["location"], p["max_walk"])
    want = exp["dispatch"][0]
    free = {}
    for st in c["stations"]:
        svc = st["service"]
        start = D.StationInput(st["id"], snapper.snap(*st["geometry"], p["max_walk"]), st["crews_total"])
        d, taken = D.dispatch(g, seg_t, target, [start], inc[svc], p["turnout_s"][svc], p["cutoff"], p)
        w = want[svc]
        assert d.missing == w["missing"]
        assert d.first_arrival_s == pytest.approx(w["first_arrival_s"], abs=1e-3)
        assert (d.full_arrival_s is None) == (w["full_arrival_s"] is None)
        assert [(a["station"], a["crews"]) for a in d.assigned] == [(a["station"], a["crews"]) for a in w["assigned"]]
        free[st["id"]] = st["crews_total"] - taken.get(st["id"], 0)
    assert free == want["free_crews_after"]


def test_dispatch_time_equals_routing_time_and_route_is_connected(city):
    c, exp, g, p, seg_t, snapper = city
    amb = next(s for s in c["stations"] if s["service"] == "ambulance")
    snap = snapper.snap(*amb["geometry"], p["max_walk"])
    r = R.route(g, seg_t, [R.Start("a1", snap, 2)], 60, p["cutoff"], p)
    for q in c["population_points"][:8]:
        target = snapper.snap(*q["geometry"], p["max_walk"])
        [st] = D.times_to(g, seg_t, target, [D.StationInput("a1", snap, 2)], 60, p["cutoff"], p)
        t, _ = R.point_times(g, r, [target], seg_t, p)
        assert st.time_s == pytest.approx(float(t[0]), abs=1e-6)
        # the route is a chain of segments ending on the incident's street
        segs = {s: i for i, s in enumerate(g.seg_ids.tolist())}
        chain = [segs[s] for s in st.route]
        assert all(g.seg_to[x] == g.seg_from[y] for x, y in zip(chain, chain[1:]))
        assert st.route[-1] in (int(g.seg_ids[target.segment]), int(g.seg_ids[g.reverse[target.segment]]))


def test_unreachable_incident_is_all_missing(city):
    c, exp, g, p, seg_t, snapper = city
    d, taken = D.dispatch(g, seg_t, None, [D.StationInput("f1", None, 2)], 2, 80, p["cutoff"], p)
    assert d.missing == 2 and not d.assigned and taken == {}
