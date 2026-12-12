"""Future-district presets: one real area of Sofia per type (future-district/data rules 1-6).

Sofia is scanned in squares of each type's size; the squares that meet the
type's criteria are kept and the one closest to the median in residents and
buildings is copied. Everything works in EPSG:32634 metres; a preset's
content is stored relative to its square's centre, so placing it is a
rotation and a shift (sct.logic.additions).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np
import psycopg
import shapely
from pyproj import Transformer
from scipy import ndimage
from shapely.geometry import box

METRIC = 32634
_TO_LONLAT = Transformer.from_crs(f"EPSG:{METRIC}", "EPSG:4326", always_xy=True)

RESIDENTIAL = {"apartments", "residential", "house", "detached", "semidetached_house", "terrace", "dormitory"}
HOUSE = {"house", "detached", "semidetached_house", "terrace"}
APARTMENT = {"apartments", "residential"}
OFFICE = {"office", "commercial"}
INDUSTRIAL = {"industrial", "warehouse", "manufacture"}
RETAIL = {"retail", "supermarket"}
UNTAGGED = {"yes"}
SHARES = ("residential_share_min", "residential_share", "house_share_min", "office_share_min",
          "industrial_share_min", "retail_office_share_min")
GEOMETRIC = ("gates_max", "access_streets_min", "road_density_km_per_km2_min", "green_share_min",
             "roads_only_on_edges")


@dataclass
class Inputs:
    """One data version in metres. Segments are directed (both directions of a
    two-way street are listed); `streets` holds each street's line once."""
    b_type: np.ndarray                   # object
    b_levels: np.ndarray                 # float, nan when not tagged
    b_start: list                        # str | None
    b_foot: np.ndarray
    b_x: np.ndarray
    b_y: np.ndarray
    p_res: np.ndarray
    p_day: np.ndarray                    # (n, 12)
    p_x: np.ndarray
    p_y: np.ndarray
    nodes: dict                          # id -> (node_type, x, y)
    segments: list                       # dicts: id, from, to, length_m, road_type, speed_limit_kmh, contraflow, line
    green: object = None                 # shapely geometry or None
    boundary: object = None              # Sofia Municipality, or None = the data's extent
    streets: list = field(default_factory=list)
    b_resland: np.ndarray | None = None  # bool: the building is inside residential land use (Q7)

    def __post_init__(self):
        if self.b_resland is None:
            self.b_resland = np.zeros(len(self.b_type), bool)
        if not self.streets:
            seen, out = set(), []
            for s in self.segments:
                k = (min(s["from"], s["to"]), max(s["from"], s["to"]), round(s["length_m"], 1))
                if k not in seen:
                    seen.add(k)
                    out.append(s["line"])
            self.streets = out
        self.street_tree = shapely.STRtree(self.streets) if self.streets else None

    def extent(self) -> tuple[float, float, float, float]:
        if self.boundary is not None:
            return self.boundary.bounds
        xs = np.concatenate([self.b_x, self.p_x, [n[1] for n in self.nodes.values()]])
        ys = np.concatenate([self.b_y, self.p_y, [n[2] for n in self.nodes.values()]])
        return float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())


def levels(b_type: np.ndarray, b_levels: np.ndarray, p: dict) -> np.ndarray:
    """Rule 3: `building:levels`, else the type default (other: the middle of its range)."""
    d = p["default_levels"]
    other = float(np.mean(d["other"])) if isinstance(d["other"], list) else float(d["other"])
    fill = np.array([d["house"] if t in HOUSE else d["apartments"] if t == "apartments" else other for t in b_type],
                    dtype=float)
    return np.where(np.isnan(b_levels), fill, b_levels)


# ---- DEGURBA (urban centre / urban cluster) -------------------------------

def degurba(x: np.ndarray, y: np.ndarray, residents: np.ndarray, p: dict):
    """Classes on a 1 km grid: 2 urban centre, 1 urban cluster, 0 rural.
    Centres: 4-connected cells ≥ centre_density with ≥ centre_total in all;
    clusters: 8-connected cells ≥ cluster_density with ≥ cluster_total.
    Returns a function (x, y) → class."""
    t = p["degurba"]
    if len(x) == 0:
        return lambda qx, qy: np.zeros(len(np.atleast_1d(qx)), dtype=int)
    x0, y0 = np.floor(x.min() / 1000) * 1000, np.floor(y.min() / 1000) * 1000
    ix, iy = ((x - x0) // 1000).astype(int), ((y - y0) // 1000).astype(int)
    grid = np.zeros((iy.max() + 1, ix.max() + 1))
    np.add.at(grid, (iy, ix), residents)
    cls = np.zeros(grid.shape, dtype=int)
    for value, dens, total, conn in ((1, t["cluster_density"], t["cluster_total"], np.ones((3, 3))),
                                     (2, t["centre_density"], t["centre_total"], None)):
        lab, n = ndimage.label(grid >= dens, structure=conn)
        if n:
            sums = ndimage.sum(grid, lab, index=np.arange(1, n + 1))
            keep = np.concatenate([[False], sums >= total])
            cls[keep[lab]] = value

    def of(qx, qy):
        qx, qy = np.atleast_1d(qx), np.atleast_1d(qy)
        jx, jy = ((qx - x0) // 1000).astype(int), ((qy - y0) // 1000).astype(int)
        ok = (jx >= 0) & (jy >= 0) & (jx < grid.shape[1]) & (jy < grid.shape[0])
        out = np.zeros(len(qx), dtype=int)
        out[ok] = cls[jy[ok], jx[ok]]
        return out
    return of


# ---- per-square numbers ----------------------------------------------------

@dataclass
class Grid:
    size: float
    x0: float
    y0: float
    nx: int
    ny: int

    def key(self, x, y) -> np.ndarray:
        ix, iy = np.floor((x - self.x0) / self.size).astype(int), np.floor((y - self.y0) / self.size).astype(int)
        k = iy * self.nx + ix
        k[(ix < 0) | (iy < 0) | (ix >= self.nx) | (iy >= self.ny)] = -1
        return k

    def square(self, k: int):
        ix, iy = k % self.nx, k // self.nx
        x, y = self.x0 + ix * self.size, self.y0 + iy * self.size
        return box(x, y, x + self.size, y + self.size)

    def centres(self) -> tuple[np.ndarray, np.ndarray]:
        k = np.arange(self.nx * self.ny)
        return self.x0 + (k % self.nx + .5) * self.size, self.y0 + (k // self.nx + .5) * self.size


def grid_for(inp: Inputs, size: float) -> Grid:
    x1, y1, x2, y2 = inp.extent()
    x0, y0 = np.floor(x1 / size) * size, np.floor(y1 / size) * size
    return Grid(size, x0, y0, int(np.ceil((x2 - x0) / size)) or 1, int(np.ceil((y2 - y0) / size)) or 1)


def effective_types(inp: Inputs, p: dict) -> np.ndarray:
    """Q7: `building=yes` inside residential land use is residential: an
    apartment building from `apartment_footprint_min`, else a house."""
    t = inp.b_type.copy()
    yes = (t == "yes") & inp.b_resland
    big = inp.b_foot >= p["apartment_footprint_min"]
    t[yes & big] = "apartments"
    t[yes & ~big] = "house"
    return t


def _group_median(keys: np.ndarray, vals: np.ndarray, n: int, min_count: int = 1) -> np.ndarray:
    med = np.full(n, np.nan)
    if len(keys):
        order = np.lexsort((vals, keys))
        k, v = keys[order], vals[order]
        uk, start, count = np.unique(k, return_index=True, return_counts=True)
        m = (v[start + (count - 1) // 2] + v[start + count // 2]) / 2
        ok = count >= min_count
        med[uk[ok]] = m[ok]
    return med


def stats(inp: Inputs, g: Grid, p: dict, urban) -> dict[str, np.ndarray]:
    """Rule 3.1: the numbers of every square of the grid."""
    n = g.nx * g.ny
    bk, pk = g.key(inp.b_x, inp.b_y), g.key(inp.p_x, inp.p_y)
    bok, pok = bk >= 0, pk >= 0

    def bsum(w):
        return np.bincount(bk[bok], weights=np.asarray(w, float)[bok], minlength=n)

    res = np.bincount(pk[pok], weights=inp.p_res[pok], minlength=n)
    day = np.bincount(pk[pok], weights=(inp.p_res * inp.p_day.mean(axis=1))[pok] if len(inp.p_res) else None,
                      minlength=n)
    types = effective_types(inp, p)
    lev = levels(types, inp.b_levels, p)
    fa = inp.b_foot * lev
    is_ = lambda kinds: np.array([t in kinds for t in types], dtype=float)
    tagged = 1 - is_(UNTAGGED)
    year = np.array([float(s[:4]) if s and s[:4].isdigit() else np.nan for s in inp.b_start])
    # Q7: the median height of the buildings that have `building:levels`, when enough have it
    has = bok & ~np.isnan(inp.b_levels)
    med = _group_median(bk[has], inp.b_levels[has], n, p["levels_tagged_min"])
    med = np.where(np.isnan(med), _group_median(bk[bok], lev[bok], n), med)
    cx, cy = g.centres()
    inside = (shapely.contains_xy(inp.boundary, cx, cy) if inp.boundary is not None else np.ones(n, bool))
    return {
        "residents": res, "day_ratio": np.divide(day, res, out=np.full(n, np.nan), where=res > 0),
        "buildings": bsum(np.ones(len(bk))), "apartments": bsum(is_(APARTMENT)),
        "floor": bsum(fa), "tagged": bsum(fa * tagged), "residential": bsum(fa * is_(RESIDENTIAL)),
        "house": bsum(fa * is_(HOUSE)), "office": bsum(fa * is_(OFFICE)), "industrial": bsum(fa * is_(INDUSTRIAL)),
        "retail": bsum(fa * is_(RETAIL)), "footprint": bsum(inp.b_foot), "median_levels": med,
        "dated": bsum(~np.isnan(year)), "after": None if not len(year) else year,
        "urban": urban(cx, cy), "inside": inside, "_bk": bk,
    }


def _between(v: np.ndarray, r) -> np.ndarray:
    lo, hi = r
    ok = ~np.isnan(v)
    if lo is not None:
        ok &= v >= lo
    if hi is not None:
        ok &= v <= hi
    return ok


def effective_criteria(c: dict, all_criteria: dict) -> dict:
    """road_grid is taken from a type-1-like square: that type's criteria without geometry, plus its own."""
    if "like" not in c:
        return c
    like = {k: v for k, v in all_criteria[c["like"]].items() if k not in GEOMETRIC and k != "size_m"}
    return {**like, **{k: v for k, v in c.items() if k != "like"}}


def criteria_masks(st: dict, c: dict, size: float, p: dict) -> dict[str, np.ndarray]:
    """Rule 3.2: one mask per criterion that needs no geometry."""
    out = {}
    km2 = size * size / 1e6
    if "residents_per_km2" in c:
        out["residents_per_km2"] = _between(st["residents"] / km2, c["residents_per_km2"])
    if any(k in c for k in SHARES):
        # tagged buildings must cover enough of the floor area for the shares to mean anything
        enough = (st["floor"] > 0) & (st["tagged"] >= p["tagged_floor_area_min"] * st["floor"])
        share = lambda k: np.divide(st[k], st["tagged"], out=np.zeros_like(st[k]), where=st["tagged"] > 0)
        for name, kind in (("residential_share_min", "residential"), ("house_share_min", "house"),
                           ("office_share_min", "office"), ("industrial_share_min", "industrial")):
            if name in c:
                out[name] = enough & (share(kind) >= c[name])
        if "residential_share" in c:
            out["residential_share"] = enough & _between(share("residential"), c["residential_share"])
        if "retail_office_share_min" in c:
            out["retail_office_share_min"] = enough & (share("retail") + share("office") >= c["retail_office_share_min"])
    if "median_levels" in c:
        out["median_levels"] = _between(st["median_levels"], c["median_levels"])
    if "apartment_buildings_min" in c:
        out["apartment_buildings_min"] = st["apartments"] >= c["apartment_buildings_min"]
    if "apartment_buildings" in c:
        out["apartment_buildings"] = _between(st["apartments"], c["apartment_buildings"])
    if "buildings" in c:
        out["buildings"] = _between(st["buildings"], c["buildings"])
    if "day_ratio_min" in c:
        out["day_ratio_min"] = np.nan_to_num(st["day_ratio"]) >= c["day_ratio_min"]
    if "footprint_share_max" in c:
        out["footprint_share_max"] = st["footprint"] / (size * size) <= c["footprint_share_max"]
    if c.get("outside_urban_centre"):
        out["outside_urban_centre"] = st["urban"] == 1
    if c.get("inside_urban_centre"):
        out["inside_urban_centre"] = st["urban"] == 2
    if "built_after_year" in c:
        if st["after"] is None:
            out["built_after_year"] = np.ones(len(st["inside"]), bool)
        else:
            bk = st["_bk"]
            late = np.bincount(bk[bk >= 0], weights=(st["after"] > c["built_after_year"])[bk >= 0],
                               minlength=len(st["inside"]))
            out["built_after_year"] = (st["dated"] == 0) | (late > 0.5 * st["dated"])
    return out


def match(st: dict, c: dict, size: float, p: dict, all_criteria: dict) -> np.ndarray:
    """Squares inside Sofia that meet every criterion without geometry."""
    m = st["inside"].copy()
    for mask in criteria_masks(st, effective_criteria(c, all_criteria), size, p).values():
        m &= mask
    return m


def street_length(inp: Inputs, sq) -> float:
    if inp.street_tree is None:
        return 0.0
    idx = inp.street_tree.query(sq)
    return float(sum(inp.streets[i].intersection(sq).length for i in idx))


def geometric_met(inp: Inputs, sq, c: dict, p: dict) -> tuple[int, int]:
    """Rule 3.2, the criteria that need the roads or green areas: (met, of)."""
    checks = []
    if "gates_max" in c:
        checks.append(lambda: len(copy_square(inp, sq, "x", p)["gates"]) <= c["gates_max"])
    if "access_streets_min" in c:
        checks.append(lambda: street_length(inp, sq) > 0)
    if "road_density_km_per_km2_min" in c:
        checks.append(lambda: street_length(inp, sq) / 1000 / (sq.area / 1e6) >= c["road_density_km_per_km2_min"])
    if "green_share_min" in c:
        checks.append(lambda: inp.green is not None
                      and inp.green.intersection(sq).area >= c["green_share_min"] * sq.area)
    if c.get("roads_only_on_edges"):
        checks.append(lambda: street_length(inp, sq) > 0
                      and street_length(inp, sq.buffer(-p["park_edge_band"])) <= 0)
    return sum(bool(f()) for f in checks), len(checks)


def geometric_ok(inp: Inputs, sq, c: dict, p: dict) -> bool:
    met, of = geometric_met(inp, sq, c, p)
    return met == of


def choose(st: dict, candidates: np.ndarray) -> list[int]:
    """Rule 3.3: candidates ordered by closeness to the median in residents and
    buildings (relative distance in each, summed); ties by square order."""
    if not len(candidates):
        return []
    r, b = st["residents"][candidates], st["buildings"][candidates]
    mr, mb = np.median(r), np.median(b)
    score = np.abs(r - mr) / max(mr, 1) + np.abs(b - mb) / max(mb, 1)
    return [int(candidates[i]) for i in np.lexsort((candidates, score))]


# ---- copying a square --------------------------------------------------------

def copy_square(inp: Inputs, sq, preset_type: str, p: dict, drop_buildings: bool = False) -> dict:
    """Rules 1, 4-6: the square's roads, buildings and population points,
    relative to its centre. Roads leaving the square are cut at its edge; each
    cut is a gate (node_type none)."""
    x1, y1, x2, y2 = sq.bounds
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    eps = 0.01                                         # coordinates come back from lon/lat with float noise
    inside = lambda x, y: x1 - eps <= x <= x2 + eps and y1 - eps <= y <= y2 + eps
    keep = {nid for nid, (_, x, y) in inp.nodes.items() if inside(x, y)}
    num: dict = {}
    nodes, gates, segs = [], [], []

    def node(key, kind, x, y, gate=False):
        if key not in num:
            num[key] = len(nodes)
            nodes.append([kind, round(x - cx, 2), round(y - cy, 2)])
            if gate:
                gates.append(num[key])
        return num[key]

    boundary = sq.boundary
    for s in inp.segments:
        a_in, b_in = s["from"] in keep, s["to"] in keep
        if not (a_in or b_in):
            continue
        line = s["line"]
        if a_in and b_in:
            a, b, part = s["from"], s["to"], line
        else:
            piece = line.intersection(sq)
            inner = inp.nodes[s["from"] if a_in else s["to"]]
            pieces = list(getattr(piece, "geoms", [piece]))
            pieces = [q for q in pieces if q.geom_type == "LineString" and q.length > 0]
            if not pieces:
                # the inside node is on the edge itself: the road leaves the square there
                k = s["from"] if a_in else s["to"]
                if shapely.Point(inner[1], inner[2]).distance(boundary) <= 0.01:
                    node(k, inner[0], inner[1], inner[2])
                    if num[k] not in gates:
                        gates.append(num[k])
                continue
            part = min(pieces, key=lambda q: q.distance(shapely.Point(inner[1], inner[2])))
            ends = [shapely.Point(part.coords[0]), shapely.Point(part.coords[-1])]
            edge = max(ends, key=lambda q: q.distance(shapely.Point(inner[1], inner[2])))
            if edge.distance(boundary) > 0.01:
                continue
            gkey = ("gate", round(edge.x, 1), round(edge.y, 1))
            node(gkey, "none", edge.x, edge.y, gate=True)
            a, b = (s["from"], gkey) if a_in else (gkey, s["to"])
        for k in (a, b):
            if not (isinstance(k, tuple)):
                t, x, y = inp.nodes[k]
                node(k, t, x, y)
        coords = [[round(x - cx, 2), round(y - cy, 2)] for x, y in part.coords]
        length = s["length_m"] * (part.length / line.length if line.length > 0 else 1)
        segs.append([num[a], num[b], round(length, 2), s["road_type"], s["speed_limit_kmh"], bool(s["contraflow"]),
                     coords])

    def within(xs, ys):
        return np.flatnonzero((xs >= x1) & (xs < x2) & (ys >= y1) & (ys < y2))

    blist, plist = [], []
    if not drop_buildings:
        lev = inp.b_levels
        for i in within(inp.b_x, inp.b_y):
            blist.append([str(inp.b_type[i]), None if np.isnan(lev[i]) else float(lev[i]), float(inp.b_foot[i]),
                          round(float(inp.b_x[i]) - cx, 2), round(float(inp.b_y[i]) - cy, 2)])
        for i in within(inp.p_x, inp.p_y):          # rule 5: residents and day_ratio of the original place
            plist.append([float(inp.p_res[i]), [float(v) for v in inp.p_day[i]],
                          round(float(inp.p_x[i]) - cx, 2), round(float(inp.p_y[i]) - cy, 2)])
    lon, lat = _TO_LONLAT.transform(cx, cy)
    return {"type": preset_type, "size_m": x2 - x1, "area_m2": round(sq.area, 1),
            "residents": round(sum(q[0] for q in plist), 1), "buildings": len(blist),
            "source_centre": [round(lon, 7), round(lat, 7)],
            "nodes": nodes, "gates": gates, "segments": segs, "building_list": blist, "population": plist}


FALLBACK_POOL = 400          # squares with the most criteria met, checked for geometry in the fallback


def build_all(inp: Inputs, p: dict) -> dict[str, dict]:
    """Rules 2-3 and Q7: one preset per type, all on different (non-overlapping)
    squares. First every type takes its best square that meets all its
    criteria; then each type still without one takes the square that meets the
    most criteria (ties by rule 3.3), marked `approximate`."""
    crit = p["preset_criteria"]
    urban = degurba(inp.p_x, inp.p_y, inp.p_res, p)
    cache: dict[float, tuple[Grid, dict]] = {}
    taken: list = []
    out: dict[str, dict] = {}

    def grid(c):
        size = float(c["size_m"])
        if size not in cache:
            g = grid_for(inp, size)
            cache[size] = (g, stats(inp, g, p, urban))
        return cache[size]

    def free(sq) -> bool:
        return all(sq.intersection(t).area <= 0 for t in taken)

    def take(t, c, sq, approximate):
        out[t] = copy_square(inp, sq, t, p, drop_buildings=c.get("drop_buildings", False))
        out[t]["approximate"] = approximate
        taken.append(sq)

    for t, c in crit.items():                               # exact matches
        g, st = grid(c)
        for k in choose(st, np.flatnonzero(match(st, c, c["size_m"], p, crit))):
            sq = g.square(k)
            if free(sq) and geometric_ok(inp, sq, c, p):
                take(t, c, sq, False)
                break

    # the fallback: the type whose best square meets the largest share of its criteria chooses first
    ranked = {}
    for t, c in crit.items():
        if t in out:
            continue
        g, st = grid(c)
        ce = effective_criteria(c, crit)
        masks = criteria_masks(st, ce, c["size_m"], p)
        score = sum((m.astype(int) for m in masks.values()), np.zeros(len(st["inside"]), int))
        cand = np.flatnonzero(st["inside"])
        if not len(cand):
            continue
        pool = cand[np.lexsort((cand, -score[cand]))][:FALLBACK_POOL]
        of = len(masks) + geometric_met(inp, g.square(int(pool[0])), ce, p)[1]
        total = {int(k): int(score[k]) + geometric_met(inp, g.square(int(k)), ce, p)[0] for k in pool}
        order = [k for level in sorted(set(total.values()), reverse=True)
                 for k in choose(st, np.array([k for k, v in total.items() if v == level]))]
        ranked[t] = (c, g, order, {k: total[k] / max(of, 1) for k in order})
    while ranked:
        best = None
        for t, (c, g, order, share) in ranked.items():
            k = next((k for k in order if free(g.square(k))), None)
            if k is not None and (best is None or share[k] > best[2]):
                best = (t, k, share[k])
        if best is None:
            break
        t, k, _ = best
        c, g, _, _ = ranked.pop(t)
        take(t, c, g.square(k), True)
    return out


# ---- database ---------------------------------------------------------------

def inputs(conn: psycopg.Connection, v: str) -> Inputs:
    from shapely import from_wkb
    b = conn.execute(
        "SELECT building_type, levels, start_date, footprint_m2, ST_X(ST_Transform(geom, 32634)), "
        "ST_Y(ST_Transform(geom, 32634)), building_type = 'yes' AND EXISTS (SELECT 1 FROM data.landuse l "
        "WHERE l.data_version = b.data_version AND l.kind = 'residential' AND ST_Intersects(l.geom, b.geom)) "
        "FROM data.building b WHERE data_version = %s ORDER BY id", (v,)).fetchall()
    pp = conn.execute(
        "SELECT residents, day_ratio, ST_X(ST_Transform(geom, 32634)), ST_Y(ST_Transform(geom, 32634)) "
        "FROM version_population_point WHERE data_version = %s ORDER BY id", (v,)).fetchall()
    nodes = {r[0]: (r[1], r[2], r[3]) for r in conn.execute(
        "SELECT id, node_type, ST_X(ST_Transform(geom, 32634)), ST_Y(ST_Transform(geom, 32634)) "
        "FROM data.road_node WHERE data_version = %s", (v,))}
    segs = [{"id": r[0], "from": r[1], "to": r[2], "length_m": r[3], "road_type": r[4], "speed_limit_kmh": r[5],
             "contraflow": r[6], "line": from_wkb(bytes(r[7]))} for r in conn.execute(
        "SELECT id, from_node, to_node, length_m, road_type, speed_limit_kmh, contraflow, "
        "ST_AsBinary(ST_Transform(geom, 32634)) FROM data.road_segment WHERE data_version = %s ORDER BY id", (v,))]
    green = conn.execute("SELECT ST_AsBinary(ST_Transform(ST_Union(geom), 32634)) FROM data.candidate_exclusion "
                         "WHERE data_version = %s", (v,)).fetchone()[0]
    bnd = conn.execute("SELECT ST_AsBinary(ST_Transform(boundary, 32634)) FROM data.osm_extract "
                       "WHERE data_version = %s", (v,)).fetchone()
    arr = lambda rows, i, dt=float: np.array([r[i] for r in rows], dtype=dt)
    return Inputs(
        b_type=np.array([r[0] for r in b], dtype=object),
        b_levels=np.array([np.nan if r[1] is None else r[1] for r in b], dtype=float),
        b_start=[r[2] for r in b], b_foot=arr(b, 3), b_x=arr(b, 4), b_y=arr(b, 5), b_resland=arr(b, 6, bool),
        p_res=arr(pp, 0), p_day=np.array([r[1] for r in pp], dtype=float).reshape(len(pp), 12),
        p_x=arr(pp, 2), p_y=arr(pp, 3), nodes=nodes, segments=segs,
        green=from_wkb(bytes(green)) if green else None,
        boundary=from_wkb(bytes(bnd[0])) if bnd and bnd[0] else None)


def store(conn: psycopg.Connection, v: str, presets: dict[str, dict]) -> None:
    conn.execute("DELETE FROM data.preset WHERE data_version = %s", (v,))
    fetch = conn.execute("SELECT fetch_id FROM data_version_fetch WHERE data_version = %s AND source = 'osm'",
                         (v,)).fetchone()[0]
    for t, c in presets.items():
        conn.execute("INSERT INTO data.preset (data_version, type, residents, buildings, area_m2, source_centre, "
                     "content, fetch_id, approximate) VALUES (%s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s, %s, %s)",
                     (v, t, c["residents"], c["buildings"], c["area_m2"], *c["source_centre"], json.dumps(c), fetch,
                      bool(c.get("approximate", False))))


def load(conn: psycopg.Connection, v: str, p: dict) -> dict[str, dict]:
    """Choose and store the presets of a data version."""
    presets = build_all(inputs(conn, v), p)
    store(conn, v, presets)
    conn.commit()
    return presets


def of_version(conn: psycopg.Connection, v: str) -> dict[str, dict]:
    return {r[0]: r[1] for r in conn.execute("SELECT type, content FROM data.preset WHERE data_version = %s", (v,))}


def summary(conn: psycopg.Connection, v: str) -> list[dict]:
    """Rule 4: what the user is shown per preset."""
    return [{"type": r[0], "residents": r[1], "buildings": r[2], "area_m2": r[3], "approximate": r[4]}
            for r in conn.execute(
        "SELECT type, residents, buildings, area_m2, approximate FROM data.preset WHERE data_version = %s ORDER BY type", (v,))]
