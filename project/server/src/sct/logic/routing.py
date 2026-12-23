"""Routing: the fastest time from the stations of one service to every node
(core/logic/routing).

All stations start at once: each gets a virtual source node joined to the
nodes it can drive to first (snapping rule 6). One Dijkstra run with
`min_only` then gives every node its fastest time and the station it came
from. Exact ties go to the station with more free crews, then the smaller
id (rule 7), by adding a tiny rank offset to the virtual edges.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from sct.logic import snapping as sn
from sct.logic.graph import Graph

TIE_EPS = 1e-7          # seconds per rank step; far below any reported precision
MIN_EDGE = 1e-6         # csgraph drops explicit zeros


@dataclass
class Start:
    station_id: str
    snap: sn.Snap
    free_crews: int


@dataclass
class Result:
    node_time: np.ndarray       # seconds from the call (turnout included); inf = unreachable
    node_station: np.ndarray    # index into `stations`, -1 = none
    stations: list[str]         # station ids in index order
    predecessors: np.ndarray    # for routes; virtual nodes are >= n_nodes
    cutoff: float

    def status(self) -> np.ndarray:
        """Per node: 'ok', 'over_cutoff' (rule 5) or 'unreachable' (rule 6)."""
        s = np.full(len(self.node_time), "ok", dtype=object)
        s[self.node_time > self.cutoff] = "over_cutoff"
        s[~np.isfinite(self.node_time)] = "unreachable"
        return s


def _min_edges(a: np.ndarray, b: np.ndarray, w: np.ndarray):
    """Keep the fastest of parallel edges: csr_matrix would add them up."""
    order = np.lexsort((w, b, a))
    a, b, w = a[order], b[order], w[order]
    first = np.ones(len(a), dtype=bool)
    first[1:] = (a[1:] != a[:-1]) | (b[1:] != b[:-1])
    return a[first], b[first], w[first]


def drive_edges(g: Graph, seg_time: np.ndarray):
    """The open segments as routing edges (from, to, seconds), sorted."""
    ok = np.isfinite(seg_time)
    return _min_edges(g.seg_from[ok], g.seg_to[ok], np.maximum(seg_time[ok], MIN_EDGE))


def route(g: Graph, seg_time: np.ndarray, starts: list[Start], turnout_s: float, cutoff: float,
          p: dict, edges=None) -> Result:
    """`edges`: `drive_edges(g, seg_time)`, when the caller has them already."""
    # rule 2: only stations with a free crew start
    active = [s for s in starts if s.free_crews > 0 and s.snap is not None]
    # rule 7 order: more free crews first, then smaller id
    ranked = sorted(active, key=lambda s: (-s.free_crews, s.station_id))
    n = g.n_nodes
    va, vb, vw = [], [], []
    for k, s in enumerate(ranked):
        for node, t in sn.start_seeds(g, s.snap, seg_time, p):
            va.append(n + k)
            vb.append(node)
            vw.append(max(turnout_s + t, MIN_EDGE) + k * TIE_EPS)
    size = n + len(ranked)
    if not ranked:
        return Result(np.full(n, np.inf), np.full(n, -1), [], np.full(n, -9999), cutoff)
    # the station edges start at nodes of their own, so they never run beside a street
    va, vb, vw = _min_edges(np.array(va, dtype=np.int64), np.array(vb, dtype=np.int64), np.array(vw, dtype=float))
    a, b, w = edges or drive_edges(g, seg_time)
    ea, eb, ew = np.concatenate([a, va]), np.concatenate([b, vb]), np.concatenate([w, vw])
    m = csr_matrix((ew, (ea, eb)), shape=(size, size))
    dist, pred, src = dijkstra(m, directed=True, indices=np.arange(n, size), min_only=True,
                               return_predecessors=True)
    node_station = np.where(np.isfinite(dist[:n]), src[:n] - n, -1)
    node_time = dist[:n].copy()
    reached = node_station >= 0
    node_time[reached] -= node_station[reached] * TIE_EPS        # remove the tie offset
    return Result(node_time, node_station, [s.station_id for s in ranked], pred, cutoff)


def point_times(g: Graph, r: Result, snaps: list[sn.Snap | None], seg_time: np.ndarray, p: dict):
    """Times at snapped points (buildings, population, map points) and the
    station each came from; inf / -1 when unreachable."""
    t = sn.arrivals(g, snaps, r.node_time, seg_time, p)
    station = np.full(len(snaps), -1)
    for i, s in enumerate(snaps):
        if s is not None and np.isfinite(t[i]):
            _, via = sn.arrival(g, s, r.node_time, seg_time, p)
            station[i] = r.node_station[via]
    return t, station


def street_times(g: Graph, r: Result, seg_time: np.ndarray) -> np.ndarray:
    """A street's time for the map (coverage/view rule 1): the time at the
    middle of the segment, coming from either end (snapping rule 4, f = 0.5)."""
    t = r.node_time[g.seg_from] + 0.5 * seg_time
    has = g.reverse >= 0
    back = np.full(g.n_segments, np.inf)
    back[has] = r.node_time[g.seg_to[has]] + 0.5 * seg_time[g.reverse[has]]
    return np.minimum(t, back)


def path(r: Result, node: int, n_nodes: int) -> list[int]:
    """Node indices from the station's first node to `node` (for dispatch routes)."""
    out = []
    while 0 <= node < n_nodes:
        out.append(int(node))
        node = int(r.predecessors[node])
    return out[::-1]
