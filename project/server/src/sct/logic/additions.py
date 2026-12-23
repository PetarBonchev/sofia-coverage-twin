"""A scenario's additions on the road network (future-district/data rules 7-14).

Additions are applied in list order. A preset is rotated and moved as one
piece and added on top of what is there (rules 7-8); its gates, and the ends
of a drawn road, are joined to the nearest road within `gate_radius`, real
or added earlier (rules 9-11, 14). The result is a new Graph used by the
scenario like the real one.

Added nodes and segments get negative ids. A split real segment keeps its id
on the part that starts at its own start node; `parts` maps every split id to
the ids of all its pieces, so works on it cover the whole street.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.ops import substring

from sct.logic import graph as G
from sct.logic import snapping as sn
from sct.scenario import ScenarioError

_TO_METRIC = Transformer.from_crs("EPSG:4326", "EPSG:32634", always_xy=True)
_TO_LONLAT = Transformer.from_crs("EPSG:32634", "EPSG:4326", always_xy=True)
END_M = 1.0              # a join this close to a segment's end uses its end node
MIN_LENGTH_M = 1.0


@dataclass
class Applied:
    graph: G.Graph
    snapper: sn.Snapper
    buildings: list[dict] = field(default_factory=list)      # building_type, levels, footprint_m2, lon, lat, addition
    population: list[dict] = field(default_factory=list)     # residents, day_ratio (12), lon, lat, addition
    notices: list[dict] = field(default_factory=list)
    parts: dict[int, list[int]] = field(default_factory=dict)
    roads: list[dict] = field(default_factory=list)          # added roads, once per street: addition, road_type, link, line
    gates: list[dict] = field(default_factory=list)          # addition, gate, lon, lat, connected
    targets: tuple | None = None          # sct.compute.targets with these additions


def notice(code: str, **params) -> dict:
    return {"code": code, "message_key": f"notice.{code}", "params": params}


class _Net:
    """The road network as editable dicts, in metres."""

    def __init__(self, g: G.Graph):
        if g.net is None:                 # once per graph: entries are replaced, never changed in place
            g.net = self._read(g)
        nodes, segs, by_pair, self.real, self.tree = g.net
        self.nodes, self.segs, self.by_pair = dict(nodes), dict(segs), dict(by_pair)
        self.in_tree = set(self.real)     # real segments whose line is still the one in the tree
        self.added: list[int] = []        # searched one by one: new segments and changed real ones
        self.parts: dict[int, list[int]] = {}
        self._node = min(0, min(self.nodes, default=0)) - 1
        self._seg = min(0, min(self.segs, default=0)) - 1

    @staticmethod
    def _read(g: G.Graph) -> tuple:
        x, y = _TO_METRIC.transform(g.node_lon, g.node_lat)
        nodes = {int(i): [t, float(a), float(b), float(lo), float(la)]
                 for i, t, a, b, lo, la in zip(g.node_ids, g.node_type, x, y, g.node_lon, g.node_lat)}
        if g.geoms is not None:
            lines = list(g.geoms)
        else:
            lines = [LineString([(x[f], y[f]), (x[t], y[t])]) for f, t in zip(g.seg_from, g.seg_to)]
        segs: dict[int, dict] = {}
        by_pair: dict[tuple[int, int], frozenset[int]] = {}
        for k, sid in enumerate(g.seg_ids.tolist()):
            sp = g.speed_limit_kmh[k]
            pair = int(g.node_ids[g.seg_from[k]]), int(g.node_ids[g.seg_to[k]])
            segs[sid] = {"from": pair[0], "to": pair[1],
                         "length_m": float(g.length_m[k]), "road_type": g.road_type[k],
                         "speed": None if np.isnan(sp) else float(sp), "contraflow": bool(g.contraflow[k]),
                         "line": lines[k], "origin": -1, "root": sid}
            by_pair[pair] = by_pair.get(pair, frozenset()) | {sid}
        return nodes, segs, by_pair, g.seg_ids.tolist(), shapely.STRtree(lines) if lines else None

    def new_node(self, kind: str, x: float, y: float) -> int:
        i, self._node = self._node, self._node - 1
        self.nodes[i] = [kind, x, y, None, None]
        return i

    def new_seg(self, a: int, b: int, length: float, road_type: str, line, origin: int, speed=None,
                contraflow=False, root=None, sid=None) -> int:
        if sid is None:
            sid, self._seg = self._seg, self._seg - 1
            self.added.append(sid)
        elif sid in self.segs:
            old = self.segs[sid]
            pair = old["from"], old["to"]
            self.by_pair[pair] = self.by_pair[pair] - {sid}
        self.by_pair[(a, b)] = self.by_pair.get((a, b), frozenset()) | {sid}
        self.segs[sid] = {"from": a, "to": b, "length_m": length, "road_type": road_type, "speed": speed,
                          "contraflow": contraflow, "line": line, "origin": origin,
                          "root": sid if root is None else root}
        return sid

    def two_way(self, a: int, b: int, road_type: str, origin: int) -> None:
        pa, pb = self.nodes[a], self.nodes[b]
        line = LineString([(pa[1], pa[2]), (pb[1], pb[2])])
        length = max(line.length, MIN_LENGTH_M)
        self.new_seg(a, b, length, road_type, line, origin)
        self.new_seg(b, a, length, road_type, line.reverse(), origin)

    # rule 9: the nearest point on a road, real or added by an earlier addition
    def nearest(self, x: float, y: float, radius: float, origin: int):
        pt = Point(x, y)
        cand = []
        if self.tree is not None:
            cand += [self.real[i] for i in self.tree.query(pt, predicate="dwithin", distance=radius)
                     if self.real[i] in self.in_tree]
        cand += [s for s in self.added if self.segs[s]["origin"] != origin]
        best = None
        for sid in cand:
            d = self.segs[sid]["line"].distance(pt)
            if d <= radius and (best is None or (d, abs(sid)) < (best[0], abs(best[1]))):
                best = (d, sid)
        return best

    def _cut(self, sid: int, along: float, n: int) -> None:
        """Segment sid becomes start→n (keeps the id) and n→end (new id)."""
        s = self.segs[sid]
        line, length = s["line"], s["line"].length
        share = along / length
        root = s["root"]
        if sid in self.in_tree:           # its line changes: search it one by one from now on
            self.in_tree.discard(sid)
            self.added.append(sid)
        self.new_seg(s["from"], n, s["length_m"] * share, s["road_type"], substring(line, 0, along),
                             s["origin"], s["speed"], s["contraflow"], root=root, sid=sid)
        second = self.new_seg(n, s["to"], s["length_m"] * (1 - share), s["road_type"],
                              substring(line, along, length), s["origin"], s["speed"], s["contraflow"], root=root)
        ps = self.parts.setdefault(root, [root])
        ps.append(second)

    def split(self, sid: int, x: float, y: float) -> int:
        """Rule 10: split at the point nearest (x, y); both directions of a
        two-way street are split at the same point. Returns the node there."""
        s = self.segs[sid]
        along = s["line"].project(Point(x, y))
        if along <= END_M:
            return s["from"]
        if along >= s["line"].length - END_M:
            return s["to"]
        at = s["line"].interpolate(along)
        n = self.new_node("intersection", at.x, at.y)
        back = sorted(r for r in self.by_pair.get((s["to"], s["from"]), ())
                      if abs(self.segs[r]["line"].length - s["line"].length) < 0.5)
        self._cut(sid, along, n)
        if back:
            r = back[0]
            self._cut(r, self.segs[r]["line"].length - along, n)
        return n

    def connect(self, node: int, radius: float, origin: int) -> bool:
        _, x, y, *_ = self.nodes[node]
        hit = self.nearest(x, y, radius, origin)
        if hit is None:
            return False
        target = self.split(hit[1], x, y)
        self.two_way(node, target, "residential", origin)
        for sid in self.added[-2:]:              # the access road made by rule 9
            self.segs[sid]["link"] = True
        return True

    def graph(self) -> G.Graph:
        live = list(self.segs)
        ids = list(self.nodes)
        xs = np.array([self.nodes[i][1] for i in ids]); ys = np.array([self.nodes[i][2] for i in ids])
        lon, lat = _TO_LONLAT.transform(xs, ys)
        nodes = []
        for k, i in enumerate(ids):
            t, _, _, lo, la = self.nodes[i]
            nodes.append((i, t, lo if lo is not None else float(lon[k]), la if la is not None else float(lat[k])))
        segs = [(s, self.segs[s]["from"], self.segs[s]["to"], self.segs[s]["length_m"], self.segs[s]["road_type"],
                 self.segs[s]["speed"], self.segs[s]["contraflow"]) for s in live]
        g = G.build(nodes, segs)
        g.geoms = [self.segs[s]["line"] for s in live]
        return g


def _place(c: dict, lon: float, lat: float, rotation: float):
    """Rule 7: local metres → map, rotated `rotation` degrees clockwise about the centre."""
    cx, cy = _TO_METRIC.transform(lon, lat)
    r = math.radians(rotation)
    cos, sin = math.cos(r), math.sin(r)
    return lambda x, y: (cx + x * cos + y * sin, cy - x * sin + y * cos)


def apply(g: G.Graph, additions: list[dict], presets: dict[str, dict], p: dict) -> Applied:
    net = _Net(g)
    out = Applied(g, None)
    radius = p["gate_radius"]
    for i, a in enumerate(additions):
        if a["kind"] == "preset":
            c = presets.get(a["type"])
            if c is None:
                raise ScenarioError("preset_not_available", {"type": a["type"]})
            to = _place(c, *a["location"], a.get("rotation", 0.0))
            ids = [net.new_node(t, *to(x, y)) for t, x, y in c["nodes"]]
            for f, t, length, rt, speed, cf, coords in c["segments"]:
                net.new_seg(ids[f], ids[t], length, rt, LineString([to(x, y) for x, y in coords]), i, speed, cf)
            for bt, lev, foot, x, y in c["building_list"]:
                lo, la = _TO_LONLAT.transform(*to(x, y))
                out.buildings.append({"building_type": bt, "levels": lev, "footprint_m2": foot, "lon": lo, "lat": la,
                                      "addition": i})
            for res, day, x, y in c["population"]:            # rule 5
                lo, la = _TO_LONLAT.transform(*to(x, y))
                out.population.append({"residents": res, "day_ratio": day, "lon": lo, "lat": la, "addition": i})
            ends = [ids[k] for k in c["gates"]]
        elif a["kind"] == "building":                           # rule 13
            lo, la = a["location"]
            out.buildings.append({"building_type": a["building_type"], "levels": None, "footprint_m2": None,
                                  "lon": lo, "lat": la, "addition": i})
            if a["residents"]:
                out.population.append({"residents": float(a["residents"]), "day_ratio": [1.0] * 12,
                                       "lon": lo, "lat": la, "addition": i})
            continue
        else:                                                   # rule 14: a drawn road
            pts = [_TO_METRIC.transform(*q) for q in a["line"]]
            ids = [net.new_node("none", x, y) for x, y in pts]
            for u, v in zip(ids, ids[1:]):
                net.two_way(u, v, a["road_type"], i)
            ends = [ids[0], ids[-1]]
        joined = 0
        for k, n in enumerate(ends):
            ok = net.connect(n, radius, i)
            gx, gy = net.nodes[n][1], net.nodes[n][2]
            glo, gla = _TO_LONLAT.transform(gx, gy)
            out.gates.append({"addition": i, "gate": k, "lon": glo, "lat": gla, "connected": ok})
            if ok:
                joined += 1
            else:
                out.notices.append(notice("gate_unconnected", addition=i, gate=k))       # rule 11
        if joined == 0:
            out.notices.append(notice("addition_unreachable", addition=i))              # rule 12
    out.graph = net.graph()
    out.snapper = sn.Snapper(out.graph)
    seen = set()
    for sid, d in net.segs.items():                             # the added roads, for the map
        if d["origin"] < 0:
            continue
        key = (min(d["from"], d["to"]), max(d["from"], d["to"]), d["origin"])
        if key in seen:
            continue
        seen.add(key)
        xs, ys = zip(*d["line"].coords)
        lon, lat = _TO_LONLAT.transform(xs, ys)
        out.roads.append({"addition": d["origin"], "road_type": d["road_type"], "link": bool(d.get("link")),
                          "line": [[round(float(a), 7), round(float(b), 7)] for a, b in zip(lon, lat)]})
    out.parts = {k: v for k, v in net.parts.items()}
    return out
