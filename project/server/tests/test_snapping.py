"""core/logic/travel-time/snapping rules 1-6 and examples."""
import numpy as np
import pytest
from pyproj import Transformer

from fixture_data import test_city, test_city_expected
from sct.logic import graph as G
from sct.logic import snapping as sn
from sct.parameters import defaults, resolve
from sct.logic import travel_time as tt

P = defaults()
TO_WGS = Transformer.from_crs("EPSG:32634", "EPSG:4326", always_xy=True)
X0, Y0 = 690000.0, 4723000.0


def line_graph(oneway=False):
    """A→B, 400 m east-west along y = Y0 (UTM), optional reverse B→A."""
    a = TO_WGS.transform(X0, Y0)
    b = TO_WGS.transform(X0 + 400, Y0)
    nodes = [(1, "none", *a), (2, "none", *b)]
    segs = [(10, 1, 2, 400.0, "residential", None, False)]
    if not oneway:
        segs.append((11, 2, 1, 400.0, "residential", None, False))
    return G.build(nodes, segs)


def wgs(x, y):
    return TO_WGS.transform(x, y)


def test_rules1_2_nearest_point_and_straight_walk():
    g = line_graph()
    s = sn.Snapper(g).snap(*wgs(X0 + 100, Y0 + 30), P["max_walk"])
    assert s.f == pytest.approx(0.25, abs=1e-3)
    assert s.walk_m == pytest.approx(30, abs=0.1)


def test_example1_point_on_the_road():
    g = line_graph(oneway=True)
    s = sn.Snap(0, 0.25, 0.0)
    node_t = np.array([100.0, np.inf])
    t, via = sn.arrival(g, s, node_t, np.array([60.0]), P)
    assert t == pytest.approx(115) and via == 0


def test_example2_point_100m_from_road_walks_80s():
    g = line_graph(oneway=True)
    t, _ = sn.arrival(g, sn.Snap(0, 0.25, 100.0), np.array([100.0, np.inf]), np.array([60.0]), P)
    assert t == pytest.approx(195)


def test_example3_and_rule3_far_point_is_unreachable():
    g = line_graph()
    snp = sn.Snapper(g)
    assert snp.snap(*wgs(X0 + 200, Y0 + 900), P["max_walk"]) is None
    assert snp.snap(*wgs(X0 + 200, Y0 + 749), P["max_walk"]) is not None
    assert snp.snap(*wgs(X0 + 200, Y0 + 900), resolve({"max_walk": 1000})["max_walk"]) is not None


def test_rule4_reverse_direction_when_faster():
    g = line_graph()
    seg_t = np.array([60.0, 60.0])
    # A at 100 s, B at 20 s; point at f = 0.25 → via A 115, via B 20 + 0.75 × 60 = 65
    t, via = sn.arrival(g, sn.Snap(0, 0.25, 0.0), np.array([100.0, 20.0]), seg_t, P)
    assert t == pytest.approx(65) and via == 1


def test_rule5_walk_speed_parameter():
    assert sn.walk_s(100, P) == pytest.approx(80)
    assert sn.walk_s(100, resolve({"walk_speed": 3.6})) == pytest.approx(100)


def test_rule6_station_start_points():
    g = line_graph()
    seeds = sn.start_seeds(g, sn.Snap(0, 0.25, 20.0), np.array([60.0, 80.0]), P)
    # walk 20 m = 16 s; to B: 0.75 × 60 = 45; back to A on the reverse: 0.25 × 80 = 20
    assert sorted(seeds) == [(0, pytest.approx(36)), (1, pytest.approx(61))]


def test_closed_side_falls_back_to_the_other():
    g = line_graph()
    t, via = sn.arrival(g, sn.Snap(0, 0.5, 0.0), np.array([10.0, 50.0]), np.array([np.inf, 60.0]), P)
    assert t == pytest.approx(80) and via == 1


def test_test_city_points_snap_and_match_expected_times():
    city, exp = test_city(), test_city_expected()["scenarios"]["empty_roads"]
    g = G.from_test_city(city)
    pts = city["population_points"]
    snaps = sn.Snapper(g).snap_many(np.array([p["geometry"][0] for p in pts]),
                                    np.array([p["geometry"][1] for p in pts]), P["max_walk"])
    assert snaps[-1] is None                                       # p9
    assert all(abs(s.walk_m - 20) < 0.05 and abs(s.f - 0.5) < 1e-3 for s in snaps[:-1])
    # node times of the ambulance from the expected answers → point times (rule 4 + 5)
    node_num = {n["id"]: i for i, n in enumerate(city["nodes"])}
    node_t = np.full(g.n_nodes, np.inf)
    for nid, t in exp["node_time_s"]["ambulance"].items():
        node_t[node_num[nid]] = t
    seg_t = np.array([exp["segment_time_s"][s["id"]] for s in city["segments"]])
    got = sn.arrivals(g, snaps, node_t, seg_t, resolve(exp["scenario"]["parameters"]))
    want = [exp["point_time_s"]["ambulance"][p["id"]] for p in pts]
    assert got[:-1] == pytest.approx(want[:-1], abs=0.05)
    assert got[-1] == np.inf
