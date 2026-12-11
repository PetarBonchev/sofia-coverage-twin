"""core/logic/routing rules 1-7 and examples."""
import heapq
import random

import numpy as np
import pytest

from fixture_data import test_city, test_city_expected
from sct.logic import graph as G
from sct.logic import routing as R
from sct.logic import snapping as sn
from sct.logic import travel_time as tt
from sct.parameters import defaults, resolve

P = defaults()


def star():
    """Stations A and B on their own nodes, joined to target node 9 by one segment each."""
    nodes = [(1, "none", 23.30, 42.70), (2, "none", 23.31, 42.70), (9, "none", 23.305, 42.70)]
    segs = [(1, 1, 9, 1000.0, "residential", None, False), (2, 2, 9, 1000.0, "residential", None, False)]
    return G.build(nodes, segs)


def at_node(i):          # a station exactly on node i: start of segment f = 0 / end f = 1
    return None


def run(times, starts, turnout=60, cutoff=2400):
    g = star()
    seg_t = np.array(times, dtype=float)
    # stations sit at the start of their segment (f = 0, no walk)
    st = [R.Start(sid, sn.Snap(seg, 0.0, 0.0), crews) for sid, seg, crews in starts]
    return g, R.route(g, seg_t, st, turnout, cutoff, P)


def test_example1_fastest_station_plus_turnout():
    g, r = run([240, 360], [("A", 0, 2), ("B", 1, 2)])
    assert r.node_time[2] == pytest.approx(300) and r.stations[r.node_station[2]] == "A"


def test_example2_station_without_free_crew_is_ignored():
    g, r = run([240, 360], [("A", 0, 0), ("B", 1, 2)])
    assert r.node_time[2] == pytest.approx(420) and r.stations[r.node_station[2]] == "B"


def test_example3_over_cutoff():
    g, r = run([50 * 60, 60 * 60], [("A", 0, 1), ("B", 1, 1)])
    assert r.status()[2] == "over_cutoff"


def test_rule6_unreachable():
    g, r = run([np.inf, np.inf], [("A", 0, 1), ("B", 1, 1)])
    assert r.status()[2] == "unreachable" and r.node_station[2] == -1
    g, r = run([240, 360], [])
    assert r.status()[2] == "unreachable"


def test_rule7_tie_more_free_crews_then_smaller_id():
    g, r = run([300, 300], [("A", 0, 1), ("B", 1, 2)])
    assert r.stations[r.node_station[2]] == "B" and r.node_time[2] == pytest.approx(360, abs=1e-6)
    g, r = run([300, 300], [("B", 1, 2), ("A", 0, 2)])
    assert r.stations[r.node_station[2]] == "A"


def test_rule3_turnout_per_service():
    city, exp = test_city(), test_city_expected()["scenarios"]["empty_roads"]
    g = G.from_test_city(city)
    p = resolve(exp["scenario"]["parameters"])
    seg_t = tt.segment_times(g, tt.Conditions("mon", 8), p)
    snapper = sn.Snapper(g)
    node_num = {n["id"]: i for i, n in enumerate(city["nodes"])}
    for st in city["stations"]:
        svc = st["service"]
        snap = snapper.snap(*st["geometry"], p["max_walk"])
        r = R.route(g, seg_t, [R.Start(st["id"], snap, st["crews_total"])], p["turnout_s"][svc], p["cutoff"], p)
        want = exp["node_time_s"][svc]
        got = {nid: r.node_time[i] for nid, i in node_num.items()}
        assert got == pytest.approx(want, abs=1e-5)                           # rules 1, 3, 4
        pts = city["population_points"]
        snaps = snapper.snap_many(np.array([q["geometry"][0] for q in pts]), np.array([q["geometry"][1] for q in pts]),
                                  p["max_walk"])
        t, _ = R.point_times(g, r, snaps, seg_t, p)
        for q, ti in zip(pts, t):
            w = exp["point_time_s"][svc][q["id"]]
            assert (ti == np.inf) if w == "unreachable" else float(ti) == pytest.approx(w, abs=1e-3), (svc, q["id"], ti, w)


def test_rule4_exact_against_plain_dijkstra():
    rnd = random.Random(7)
    n = 60
    nodes = [(i, "none", 23.3 + rnd.random() / 50, 42.7 + rnd.random() / 50) for i in range(n)]
    segs, k = [], 0
    for _ in range(240):
        a, b = rnd.randrange(n), rnd.randrange(n)
        if a != b:
            segs.append((k, a, b, rnd.uniform(50, 900), "residential", None, False))
            k += 1
    g = G.build(nodes, segs)
    seg_t = np.array([rnd.uniform(5, 120) for _ in segs])
    starts = [R.Start("s1", sn.Snap(0, 0.3, 0.0), 1), R.Start("s2", sn.Snap(5, 0.8, 10.0), 1)]
    r = R.route(g, seg_t, starts, 60, 1e9, P)
    dist = {}
    heap = []
    for s in starts:
        for node, t in sn.start_seeds(g, s.snap, seg_t, P):
            heapq.heappush(heap, (60 + t, node))
    while heap:
        d, u = heapq.heappop(heap)
        if u in dist:
            continue
        dist[u] = d
        for i in np.nonzero(g.seg_from == u)[0]:
            heapq.heappush(heap, (d + seg_t[i], int(g.seg_to[i])))
    for i in range(n):
        assert r.node_time[i] == pytest.approx(dist.get(i, np.inf), abs=1e-5)


def test_street_time_is_midpoint_from_either_end():
    g, r = run([240, 360], [("A", 0, 1), ("B", 1, 1)])
    st = R.street_times(g, r, np.array([240.0, 360.0]))
    assert st[0] == pytest.approx(60 + 120) and st[1] == pytest.approx(60 + 180)


def test_path_back_to_the_station():
    g, r = run([240, 360], [("A", 0, 1), ("B", 1, 1)])
    assert R.path(r, 2, g.n_nodes) == [2]   # node 9 is reached straight from the virtual start
