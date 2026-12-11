"""Build the test city (quality/fixtures rule 1) and work out its answers.

Run once inside the api container:
    python tests/fixtures/test_city/make_city.py

It writes city.json and expected.json next to itself. The answers are
computed straight from the spec formulas with plain Python (no product
code), so product tests compare against an independent result. A few of
them are also checked by hand in README.md. Change this file, city.json
and expected.json only together, in one commit (rule 5).
"""
from __future__ import annotations

import heapq
import json
import math
from pathlib import Path

from pyproj import Transformer

HERE = Path(__file__).parent
CRS_METRIC = "EPSG:32634"          # UTM 34N, metres
E0, N0 = 690000.0, 4723000.0       # south-west corner of the town
SPACING = 200.0
TO_WGS84 = Transformer.from_crs(CRS_METRIC, "EPSG:4326", always_xy=True)

# ---------------------------------------------------------------- parameters
# Defaults from the specs (copied, not imported: the answers must not depend
# on product code).
BASE = {"primary": 50, "residential": 30}
OVERSPEED, BONUS, CONTRAFLOW = 1.2, 1.7, 0.5
DELAY = {"traffic_signals": 5, "roundabout": 6, "crossing": 1, "intersection": 2, "none": 0}
ROAD_WEIGHT = {"primary": 1.2, "residential": 0.4}
TURNOUT = {"ambulance": 60, "fire": 80}
MAX_WALK, WALK_KMH, CUTOFF = 750.0, 4.5, 2400
HOUR_CURVE_8 = 0.6
LIMITS = {"ambulance": (480, 900), "fire": 600}
MON_08_CONGESTION = 0.73           # city_congestion[mon][8]


def xy(col: float, row: float) -> tuple[float, float]:
    """Grid position → metres. Row 0 is the north street, col 0 the west one."""
    return E0 + col * SPACING, N0 + (4 - row) * SPACING


def lonlat(x: float, y: float) -> list[float]:
    lon, lat = TO_WGS84.transform(x, y)
    return [round(lon, 8), round(lat, 8)]


# ---------------------------------------------------------------- the town
def node_type(r: int, c: int) -> str:
    if (r, c) == (2, 2):
        return "roundabout"
    if (r, c) in ((1, 1), (3, 3)):
        return "traffic_signals"
    corner = r in (0, 4) and c in (0, 4)
    return "none" if corner else "intersection"


nodes = []
for r in range(5):
    for c in range(5):
        x, y = xy(c, r)
        nodes.append({"id": f"n{r}{c}", "node_type": node_type(r, c), "x": x, "y": y,
                      "geometry": lonlat(x, y)})
node_by_id = {n["id"]: n for n in nodes}

# Streets: 5 east-west (rows) and 5 north-south (cols). Row 2 and col 2 are
# primary; the rest residential. Row 1 is one-way, westbound.
segments = []


def add_street_piece(a: str, b: str, road_type: str, oneway_ab: bool | None) -> None:
    """oneway_ab: None = two-way; True = one-way a→b (b→a is contraflow)."""
    for frm, to, contra in ((a, b, False), (b, a, bool(oneway_ab))):
        na, nb = node_by_id[frm], node_by_id[to]
        segments.append({
            "id": f"{frm}-{to}", "from_node": frm, "to_node": to, "length_m": 200.0,
            "road_type": road_type, "speed_limit_kmh": None, "contraflow": contra,
            "geometry": [na["geometry"], nb["geometry"]],
        })


for r in range(5):
    for c in range(4):
        rt = "primary" if r == 2 else "residential"
        if r == 1:   # one-way westbound: normal direction is c+1 → c
            add_street_piece(f"n{r}{c+1}", f"n{r}{c}", rt, True)
        else:
            add_street_piece(f"n{r}{c}", f"n{r}{c+1}", rt, None)
for c in range(5):
    for r in range(4):
        rt = "primary" if c == 2 else "residential"
        add_street_piece(f"n{r}{c}", f"n{r+1}{c}", rt, None)

stations = [
    {"id": "a1", "service": "ambulance", "name": "North-west ambulance", "node": "n00", "crews_total": 2},
    {"id": "f1", "service": "fire", "name": "South-east fire", "node": "n44", "crews_total": 2},
]
for s in stations:
    n = node_by_id[s.pop("node")]
    s["x"], s["y"], s["geometry"] = n["x"], n["y"], n["geometry"]

# Population points: 20 m off the middle of one segment (so f = 0.5 and the
# walk is 20 m), except p9, 900 m south of the town (unreachable).
# (id, segment it lies beside, offset dx, dy in metres, residents, day_ratio)
POINTS = [
    ("p1", "n00-n01", 0, -20, 1000, 0.5),
    ("p2", "n03-n04", 0, -20, 800, 1.5),
    ("p3", "n12-n11", 0, -20, 1200, 1.0),
    ("p4", "n22-n23", 0, -20, 600, 2.0),
    ("p5", "n20-n30", 20, 0, 900, 0.8),
    ("p6", "n14-n24", -20, 0, 700, 1.2),
    ("p7", "n41-n42", 0, 20, 1100, 0.6),
    ("p8", "n33-n34", 0, -20, 500, 3.0),
]
DISTRICTS = [  # west and east halves; generous margins so p9 is inside
    {"id": 1, "name_en": "West", "name_bg": "Запад", "x0": E0 - 200, "x1": E0 + 400},
    {"id": 2, "name_en": "East", "name_bg": "Изток", "x0": E0 + 400, "x1": E0 + 1000},
]


def district_of(x: float) -> int:
    # core/data/districts rule 4: on a border → smaller id
    return min(d["id"] for d in DISTRICTS if d["x0"] <= x <= d["x1"])


points = []
seg_by_id = {s["id"]: s for s in segments}
for pid, sid, dx, dy, residents, ratio in POINTS:
    s = seg_by_id[sid]
    a, b = node_by_id[s["from_node"]], node_by_id[s["to_node"]]
    x, y = (a["x"] + b["x"]) / 2 + dx, (a["y"] + b["y"]) / 2 + dy
    points.append({"id": pid, "x": x, "y": y, "geometry": lonlat(x, y), "residents": residents,
                   "day_ratio": ratio, "district": district_of(x)})
far_x, far_y = E0 + 300, N0 - 900
points.append({"id": "p9", "x": far_x, "y": far_y, "geometry": lonlat(far_x, far_y), "residents": 100,
               "day_ratio": 1.0, "district": district_of(far_x)})

# Buildings: one at every population point, plus b10, an unreachable shed
# 900 m from any road with no residents.
buildings = [{"id": f"b{p['id'][1:]}", "x": p["x"], "y": p["y"], "geometry": p["geometry"],
              "building_type": "apartments", "district": p["district"]} for p in points]
buildings[-1]["building_type"] = "house"
buildings.append({"id": "b10", "x": E0 + 700, "y": N0 - 900, "geometry": lonlat(E0 + 700, N0 - 900),
                  "building_type": "shed", "district": district_of(E0 + 700)})

districts = []
for d in DISTRICTS:
    ring = [(d["x0"], N0 - 1000), (d["x1"], N0 - 1000), (d["x1"], N0 + 1000), (d["x0"], N0 + 1000), (d["x0"], N0 - 1000)]
    districts.append({"id": d["id"], "name_en": d["name_en"], "name_bg": d["name_bg"],
                      "residents_2021": sum(p["residents"] for p in points if p["district"] == d["id"]),
                      "geometry": [[lonlat(x, y) for x, y in ring]]})


# ---------------------------------------------------------------- the answers
def segment_time(s: dict, congestion: float) -> float:
    base = BASE[s["road_type"]]
    tod = 1 / (1 + congestion * 1.0 * ROAD_WEIGHT[s["road_type"]])   # season normal
    traffic = min(1.0, tod * BONUS)
    speed = base * OVERSPEED * traffic * 1.0 * 1.0 * (CONTRAFLOW if s["contraflow"] else 1.0)
    return s["length_m"] / (speed * 1000 / 3600) + DELAY[node_by_id[s["to_node"]]["node_type"]]


def dijkstra(start: str, seg_t: dict[str, float]) -> dict[str, float]:
    out_edges: dict[str, list] = {}
    for s in segments:
        out_edges.setdefault(s["from_node"], []).append((s["to_node"], seg_t[s["id"]]))
    dist = {start: 0.0}
    heap = [(0.0, start)]
    while heap:
        d, n = heapq.heappop(heap)
        if d > dist[n]:
            continue
        for m, t in out_edges.get(n, []):
            if d + t < dist.get(m, math.inf):
                dist[m] = d + t
                heapq.heappush(heap, (d + t, m))
    return dist


def snap(x: float, y: float) -> tuple[float, str, float]:
    """Nearest segment (one per street piece; either direction) → (walk m, segment id, f)."""
    best = None
    for s in segments:
        a, b = node_by_id[s["from_node"]], node_by_id[s["to_node"]]
        vx, vy = b["x"] - a["x"], b["y"] - a["y"]
        f = max(0.0, min(1.0, ((x - a["x"]) * vx + (y - a["y"]) * vy) / (vx * vx + vy * vy)))
        d = math.hypot(a["x"] + f * vx - x, a["y"] + f * vy - y)
        if best is None or d < best[0] - 1e-9:
            best = (d, s["id"], f)
    return best


def reverse_of(sid: str) -> str:
    a, b = sid.split("-")
    return f"{b}-{a}"


def point_time(x, y, node_t, seg_t, turnout) -> float | str:
    walk, sid, f = snap(x, y)
    if walk > MAX_WALK:
        return "unreachable"
    s = seg_by_id[sid]
    t = node_t.get(s["from_node"], math.inf) + f * seg_t[sid]
    rid = reverse_of(sid)
    if rid in seg_by_id:
        t = min(t, node_t.get(s["to_node"], math.inf) + (1 - f) * seg_t[rid])
    if t == math.inf:
        return "unreachable"
    total = turnout + t + walk / (WALK_KMH * 1000 / 3600)
    return "over_cutoff" if total > CUTOFF else round(total, 6)


def weighted_kpis(times: list, weights: list, limits: tuple) -> dict:
    as_num = [CUTOFF if isinstance(t, str) else t for t in times]
    total = sum(weights)
    out = {}
    for lim in limits:
        out[f"reached_{lim // 60}"] = round(sum(w for t, w in zip(times, weights) if not isinstance(t, str) and t <= lim) / total, 6)
    out["avg_time_s"] = round(sum(t * w for t, w in zip(as_num, weights)) / total, 6)
    acc = 0.0
    for t, w in sorted(zip(as_num, weights)):
        acc += w
        if acc >= 0.9 * total - 1e-9:
            out["p90_time_s"] = round(t, 6)
            break
    return out


def people_present(p: dict, weekday: bool) -> float:
    day = HOUR_CURVE_8 if weekday else 0.0
    return p["residents"] * ((1 - day) + day * p["day_ratio"])


def solve(congestion: float, free: dict[str, int]) -> dict:
    seg_t = {s["id"]: round(segment_time(s, congestion), 6) for s in segments}
    res = {"segment_time_s": seg_t, "node_time_s": {}, "point_time_s": {}, "building_time_s": {}}
    for st in stations:
        svc = st["service"]
        if free[st["id"]] == 0:   # routing rule 2; one station per service here
            res["node_time_s"][svc] = {n["id"]: "unreachable" for n in nodes}
            res["point_time_s"][svc] = {p["id"]: "unreachable" for p in points}
            res["building_time_s"][svc] = {b["id"]: "unreachable" for b in buildings}
            continue
        start = next(n["id"] for n in nodes if (n["x"], n["y"]) == (st["x"], st["y"]))
        node_t = dijkstra(start, seg_t)
        res["node_time_s"][svc] = {n: round(TURNOUT[svc] + t, 6) for n, t in sorted(node_t.items())}
        res["point_time_s"][svc] = {p["id"]: point_time(p["x"], p["y"], node_t, seg_t, TURNOUT[svc]) for p in points}
        res["building_time_s"][svc] = {b["id"]: point_time(b["x"], b["y"], node_t, seg_t, TURNOUT[svc]) for b in buildings}
    res["kpis"] = kpis(res)
    return res


def kpis(res: dict) -> dict:
    def block(pts, blds):
        present = [people_present(p, True) for p in pts]
        residents = [p["residents"] for p in pts]
        at = [res["point_time_s"]["ambulance"][p["id"]] for p in pts]
        ft = [res["point_time_s"]["fire"][p["id"]] for p in pts]
        bt = [res["building_time_s"]["fire"][b["id"]] for b in blds]
        amb = weighted_kpis(at, present, LIMITS["ambulance"])
        fire = weighted_kpis(ft, residents, (LIMITS["fire"],))
        fire["buildings_10"] = round(sum(1 for t in bt if not isinstance(t, str) and t <= LIMITS["fire"]) / len(bt), 6)
        slow = lambda t, lim: isinstance(t, str) or t > lim  # noqa: E731
        white = sum(w for a, f, w in zip(at, ft, present) if slow(a, 480) and slow(f, 600))
        return {"ambulance": amb, "fire": fire, "white_spot_people": round(white, 6),
                "people_present": round(sum(present), 6), "residents": sum(residents)}

    out = {"city": block(points, buildings), "districts": {}}
    for d in districts:
        out["districts"][str(d["id"])] = block([p for p in points if p["district"] == d["id"]],
                                               [b for b in buildings if b["district"] == d["id"]])
    return out


def dispatch(base: dict, incident_point: str, need: dict[str, int], free: dict[str, int]) -> dict:
    """dispatch rules 2–7 with one station per service."""
    out = {}
    for st in stations:
        svc = st["service"]
        t = base["point_time_s"][svc][incident_point]
        n = need[svc]
        take = min(n, free[st["id"]]) if not isinstance(t, str) else 0
        free[st["id"]] -= take
        out[svc] = {
            "assigned": [{"station": st["id"], "crews": take, "arrival_s": t}] if take else [],
            "first_arrival_s": t if take else None,
            "full_arrival_s": t if take == n and n else None,
            "missing": n - take,
        }
    out["free_crews_after"] = dict(free)
    return out


ZERO = {d: [0.0] * 24 for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}
TIME = "2026-12-14T08:00:00+02:00"   # a Monday
full = {s["id"]: s["crews_total"] for s in stations}

empty = solve(0.0, full)
rush = solve(MON_08_CONGESTION, full)
free = dict(full)
inc = dispatch(empty, "p4", {"ambulance": 1, "fire": 3}, free)
after = solve(0.0, free)

city = {
    "about": "Made-up 5 x 5 test town (quality/fixtures rule 1). Built by make_city.py.",
    "crs_metric": CRS_METRIC,
    "nodes": nodes, "segments": segments, "stations": stations,
    "population_points": points, "buildings": buildings, "districts": districts,
}
expected = {
    "about": "Answers for city.json, from the spec formulas (see make_city.py, README.md).",
    "scenarios": {
        "empty_roads": {"scenario": {"time": TIME, "weather": "clear", "parameters": {"city_congestion": ZERO}}, **empty},
        "rush_hour": {"scenario": {"time": TIME, "weather": "clear"}, **rush},
        "incident_then_coverage": {
            "scenario": {"time": TIME, "weather": "clear", "parameters": {"city_congestion": ZERO},
                         "incidents": [{"location": next(p["geometry"] for p in points if p["id"] == "p4"),
                                        "ambulance": 1, "fire": 3}]},
            "dispatch": [inc],
            **after,
        },
    },
    "people_present_weekend": {p["id"]: p["residents"] for p in points},
}

for name, data in (("city.json", city), ("expected.json", expected)):
    (HERE / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote city.json and expected.json")
