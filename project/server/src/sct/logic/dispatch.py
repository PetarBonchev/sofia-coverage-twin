"""Dispatch of crews to an incident (core/logic/dispatch).

The time from every station to the incident comes from one Dijkstra run on
the reversed graph, started at the incident's snapped position: it gives the
driving time from every node to the incident, and each station adds its own
start (turnout, walk to its road, part of its segment).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from sct.logic import snapping as sn
from sct.logic.graph import Graph
from sct.logic.routing import MIN_EDGE, _min_edges


@dataclass
class StationInput:
    id: str
    snap: sn.Snap | None
    free_crews: int


@dataclass
class StationTime:
    station: str
    time_s: float | None            # None: over the cutoff or unreachable (rule 7)
    route: list[int]                # segment ids from the station to the incident
    free_crews: int


@dataclass
class ServiceDispatch:
    assigned: list[dict] = field(default_factory=list)   # {station, crews, arrival_s, route}
    first_arrival_s: float | None = None
    full_arrival_s: float | None = None
    missing: int = 0
    stations: list[StationTime] = field(default_factory=list)


def times_to(g: Graph, seg_time: np.ndarray, target: sn.Snap, starts: list[StationInput], turnout_s: float,
             cutoff: float, p: dict, node_times=None) -> list[StationTime]:
    """Rule 2: time and route from every station to the incident."""
    n = g.n_nodes
    ok = np.isfinite(seg_time)
    idx = np.nonzero(ok)[0]
    # reversed graph: edge to → from, keeping which segment it is
    a, b, w = g.seg_to[ok], g.seg_from[ok], np.maximum(seg_time[ok], MIN_EDGE)
    # virtual target node n: reached from A (f × t(A→B)) or from B ((1 - f) × t(B→A))
    va, vb, vw = [], [], []
    sa, sb = int(g.seg_from[target.segment]), int(g.seg_to[target.segment])
    if np.isfinite(seg_time[target.segment]):
        va.append(n); vb.append(sa); vw.append(max(target.f * seg_time[target.segment], MIN_EDGE))
    r = int(g.reverse[target.segment])
    if r >= 0 and np.isfinite(seg_time[r]):
        va.append(n); vb.append(sb); vw.append(max((1 - target.f) * seg_time[r], MIN_EDGE))
    ea, eb, ew = _min_edges(np.concatenate([a, np.array(va, dtype=np.int64)]),
                            np.concatenate([b, np.array(vb, dtype=np.int64)]), np.concatenate([w, vw]))
    m = csr_matrix((ew, (ea, eb)), shape=(n + 1, n + 1))
    dist, pred = dijkstra(m, directed=True, indices=n, return_predecessors=True)
    end_walk = sn.walk_s(target.walk_m, p)

    if node_times is not None:
        node_times(dist[:n] + turnout_s + end_walk)

    # fastest segment between two nodes, for routes
    best_seg: dict[tuple[int, int], int] = {}
    for i in idx.tolist():
        key = (int(g.seg_from[i]), int(g.seg_to[i]))
        if key not in best_seg or seg_time[i] < seg_time[best_seg[key]]:
            best_seg[key] = i

    out = []
    for s in starts:
        if s.snap is None:
            out.append(StationTime(s.id, None, [], s.free_crews))
            continue
        best, first_node, first_seg = np.inf, -1, -1
        for node, t0 in sn.start_seeds(g, s.snap, seg_time, p):
            t = t0 + dist[node]
            if t < best:
                best, first_node = t, node
        total = turnout_s + best + end_walk
        if not np.isfinite(total) or total > cutoff:
            out.append(StationTime(s.id, None, [], s.free_crews))
            continue
        route = [int(g.seg_ids[s.snap.segment])] if first_node in (int(g.seg_to[s.snap.segment]),) else []
        if not route and g.reverse[s.snap.segment] >= 0 and s.snap.f > 1e-9:
            route = [int(g.seg_ids[g.reverse[s.snap.segment]])]
        node = first_node
        while 0 <= node < n:
            nxt = int(pred[node])
            if nxt == n or nxt < 0:
                break
            route.append(int(g.seg_ids[best_seg[(node, nxt)]]))
            node = nxt
        if not route or route[-1] != int(g.seg_ids[target.segment]):
            last = target.segment if node == sa else (r if r >= 0 else target.segment)
            route.append(int(g.seg_ids[last]))
        out.append(StationTime(s.id, float(total), route, s.free_crews))
    return out


def assign(times: list[StationTime], need: int) -> tuple[ServiceDispatch, dict[str, int]]:
    """Rules 3, 4, 6, 7: fastest first (ties: more free crews, then smaller id);
    take crews until the need is met. Returns the result and crews taken per station."""
    usable = [t for t in times if t.time_s is not None and t.free_crews > 0]
    usable.sort(key=lambda t: (t.time_s, -t.free_crews, t.station))
    d = ServiceDispatch(stations=times)
    taken: dict[str, int] = {}
    left = need
    for t in usable:
        if left == 0:
            break
        k = min(left, t.free_crews)
        taken[t.station] = k
        left -= k
        d.assigned.append({"station": t.station, "crews": k, "arrival_s": t.time_s, "route": t.route})
    if d.assigned:
        d.first_arrival_s = d.assigned[0]["arrival_s"]
    d.missing = left
    d.full_arrival_s = d.assigned[-1]["arrival_s"] if (d.assigned and left == 0) else None
    return d, taken


def dispatch(g: Graph, seg_time: np.ndarray, target: sn.Snap | None, starts: list[StationInput], need: int,
             turnout_s: float, cutoff: float, p: dict) -> tuple[ServiceDispatch, dict[str, int]]:
    """One service, one incident. Rule 5: the caller lowers free crews by the
    returned `taken` before the next incident and the coverage run."""
    if need == 0:
        return ServiceDispatch(), {}
    if target is None:                       # the incident itself is unreachable
        return ServiceDispatch(missing=need, stations=[StationTime(s.id, None, [], s.free_crews) for s in starts]), {}
    times = times_to(g, seg_time, target, starts, turnout_s, cutoff, p)
    return assign(times, need)
