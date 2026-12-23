"""Snapping a point to the road network (core/logic/travel-time/snapping)."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np
import shapely
from pyproj import Transformer

from sct.logic.graph import Graph

METRIC = "EPSG:32634"
_TO_METRIC = Transformer.from_crs("EPSG:4326", METRIC, always_xy=True)


@dataclass(frozen=True)
class Snap:
    segment: int          # segment index in the Graph
    f: float              # share of the segment's length from its start, 0-1
    walk_m: float


UNREACHABLE = None


class Snaps(list):
    """Snapped points (Snap or None), with their arrays made once. Not to be changed after that."""

    @cached_property
    def arrays(self) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Of the reachable points: index in the list, segment, f, walk_m."""
        ok = [i for i, s in enumerate(self) if s is not None]
        return (np.array(ok, dtype=int), np.array([self[i].segment for i in ok], dtype=int),
                np.array([self[i].f for i in ok], dtype=float), np.array([self[i].walk_m for i in ok], dtype=float))


class Snapper:
    """Nearest-segment lookup. The two directions of a street share one line,
    so only one of each pair is indexed; rule 4 tries the other direction."""

    def __init__(self, g: Graph):
        self.g = g
        if g.geoms is not None:
            lines = np.array(g.geoms, dtype=object)
        else:
            x, y = _TO_METRIC.transform(g.node_lon, g.node_lat)
            lines = shapely.linestrings(np.stack([
                np.stack([x[g.seg_from], y[g.seg_from]], axis=1),
                np.stack([x[g.seg_to], y[g.seg_to]], axis=1)], axis=1))
        idx = np.arange(g.n_segments)
        keep = (g.reverse < 0) | (idx < g.reverse)
        self.indexed = idx[keep]
        self.lines = lines
        self.tree = shapely.STRtree(lines[keep])

    def snap_many(self, lon: np.ndarray, lat: np.ndarray, max_walk: float) -> list[Snap | None]:
        """Rules 1-3 for many points at once."""
        x, y = _TO_METRIC.transform(np.asarray(lon, float), np.asarray(lat, float))
        pts = shapely.points(x, y)
        (pi, ti), dist = self.tree.query_nearest(pts, return_distance=True, all_matches=False)
        out = Snaps([UNREACHABLE] * len(pts))
        valid = dist <= max_walk
        seg = self.indexed[ti[valid]]
        lines = self.lines[seg]
        fraction = shapely.line_locate_point(lines, pts[pi[valid]], normalized=True)
        fraction[shapely.length(lines) == 0] = 0
        for i, j, f, d in zip(pi[valid].tolist(), seg.tolist(), fraction.tolist(), dist[valid].tolist()):
            out[i] = Snap(j, f, d)
        return out

    def snap(self, lon: float, lat: float, max_walk: float) -> Snap | None:
        return self.snap_many(np.array([lon]), np.array([lat]), max_walk)[0]


def walk_s(walk_m: float, p: dict) -> float:
    """Rule 5: walking time at `walk_speed`."""
    return walk_m / (p["walk_speed"] * 1000 / 3600)


def arrival(g: Graph, s: Snap, node_time: np.ndarray, seg_time: np.ndarray, p: dict) -> tuple[float, int]:
    """Rule 4 + 5: time to the snapped point plus the walk. Returns (time,
    node index the time came through); np.inf when neither end is reached."""
    a, b = int(g.seg_from[s.segment]), int(g.seg_to[s.segment])
    best, via = node_time[a] + _part(s.f, seg_time[s.segment]), a
    r = int(g.reverse[s.segment])
    if r >= 0:
        t = node_time[b] + _part(1 - s.f, seg_time[r])
        if t < best:
            best, via = t, b
    return best + walk_s(s.walk_m, p), via


def arrivals(g: Graph, snaps: list[Snap | None], node_time: np.ndarray, seg_time: np.ndarray,
             p: dict) -> np.ndarray:
    """Rule 4 + 5 for many snapped points; np.inf for unreachable ones."""
    return prepare_arrivals(g, snaps, seg_time, p)(node_time)


def prepare_arrivals(g: Graph, snaps: list[Snap | None], seg_time: np.ndarray, p: dict):
    """Compile the last partial edges once for all origins on this graph."""
    ok, seg, f, walk_m = (snaps if isinstance(snaps, Snaps) else Snaps(snaps)).arrays
    walk = walk_m / (p["walk_speed"] * 1000 / 3600)
    forward = np.multiply(f, seg_time[seg], out=np.zeros_like(f), where=f > 0)
    rev = g.reverse[seg]
    share = 1 - f
    back = np.multiply(share, seg_time[rev], out=np.zeros_like(f), where=share > 0)
    back[rev < 0] = np.inf
    starts, ends = g.seg_from[seg], g.seg_to[seg]

    def times(node_time):
        out = np.full(len(snaps), np.inf)
        out[ok] = np.minimum(node_time[starts] + forward, node_time[ends] + back) + walk
        return out
    return times


def _part(share: float, t: float) -> float:
    """share × t, where no distance takes no time even on a closed segment."""
    return 0.0 if share <= 0 else share * t


def start_seeds(g: Graph, s: Snap, seg_time: np.ndarray, p: dict) -> list[tuple[int, float]]:
    """Rule 6: a station snapped onto A→B can drive on to B, or back to A on
    the reverse segment; its walking time is added at the start."""
    w = walk_s(s.walk_m, p)
    a, b = int(g.seg_from[s.segment]), int(g.seg_to[s.segment])
    seeds = [(b, w + _part(1 - s.f, seg_time[s.segment]))]
    r = int(g.reverse[s.segment])
    if r >= 0:
        seeds.append((a, w + _part(s.f, seg_time[r])))
    # a station exactly on a node is at that node
    if s.f <= 1e-9:
        seeds.append((a, w))
    elif s.f >= 1 - 1e-9:
        seeds.append((b, w))
    return [(n, t) for n, t in seeds if np.isfinite(t)]
