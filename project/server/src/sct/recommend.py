"""Recommended station locations: the optimiser (recommend/logic rules 1-3, 6).

The headline KPI of a service is the share of people (ambulance: present,
fire: residents) at points reached within the limit. Placing stations on
ideal points to maximise it is a maximal covering problem; it is solved
exactly as an integer program (scipy milp / HiGHS), so the result is optimal
(rule 3), not a greedy approximation.

- `add`: choose k ideal points; points already reached stay reached.
- `move`: choose k stations that have a free crew to take away and k ideal
  points; a moved station keeps its crews.
- `redesign`: every station of the service with a free crew is placed anew.
Only the chosen service changes (rule 6).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linear_sum_assignment, milp
from scipy.sparse import csr_matrix, hstack, identity
from scipy.sparse.csgraph import dijkstra

from sct import compute
from sct import scenario as S
from sct.logic import routing as R
from sct.logic import snapping as sn

MODES = ("add", "move", "redesign")
CHUNK = 64


class RecommendError(Exception):
    def __init__(self, code: str, params: dict | None = None):
        super().__init__(code)
        self.code, self.params = code, params or {}


# ---- coverage ------------------------------------------------------------------

def coverage(g, seg_time: np.ndarray, sources: list[sn.Snap | None], targets: list[sn.Snap | None],
             turnout_s: float, limit: float, p: dict) -> csr_matrix:
    """Boolean (sources × targets): target reached within `limit` from a
    station at the source (turnout and walking included)."""
    n = g.n_nodes
    ok = np.isfinite(seg_time)
    a, b, w = g.seg_from[ok], g.seg_to[ok], np.maximum(seg_time[ok], R.MIN_EDGE)
    va, vb, vw = [], [], []
    for k, s in enumerate(sources):
        if s is None:
            continue
        for node, t in sn.start_seeds(g, s, seg_time, p):
            va.append(n + k); vb.append(node); vw.append(max(turnout_s + t, R.MIN_EDGE))
    size = n + len(sources)
    ea, eb, ew = R._min_edges(np.concatenate([a, np.array(va, dtype=np.int64)]),
                              np.concatenate([b, np.array(vb, dtype=np.int64)]),
                              np.concatenate([w, np.array(vw, dtype=float)]))
    m = csr_matrix((ew, (ea, eb)), shape=(size, size))
    rows, cols = [], []
    for start in range(0, len(sources), CHUNK):
        idx = np.arange(start, min(start + CHUNK, len(sources)))
        dist = dijkstra(m, directed=True, indices=n + idx, limit=limit)
        for r, k in enumerate(idx):
            t = sn.arrivals(g, targets, dist[r, :n], seg_time, p)
            hit = np.flatnonzero(t <= limit)
            rows.append(np.full(len(hit), k)); cols.append(hit)
    rows = np.concatenate(rows) if rows else np.array([], int)
    cols = np.concatenate(cols) if cols else np.array([], int)
    return csr_matrix((np.ones(len(rows), dtype=bool), (rows, cols)), shape=(len(sources), len(targets)))


# ---- the optimiser ------------------------------------------------------------

@dataclass
class Solution:
    chosen: list[int]             # ideal point indices
    removed: list[int]            # existing station indices (move)
    covered_weight: float
    optimal: bool


def solve(cover: csr_matrix, weight: np.ndarray, k: int, existing: csr_matrix | None = None,
          movable: np.ndarray | None = None, mode: str = "add", time_limit: float | None = None) -> Solution:
    """cover: ideal points × points; existing: stations × points; movable:
    stations that may move (move mode). Maximises the covered weight."""
    J, n_pts = cover.shape
    weight = np.asarray(weight, float)
    exist = existing if existing is not None else csr_matrix((0, n_pts), dtype=bool)
    if mode == "add":
        already = np.asarray(exist.sum(axis=0)).ravel() > 0
    else:
        already = np.zeros(n_pts, bool)
    # points worth a variable: weight > 0, not already reached, reachable by an ideal point or a station
    reach = (np.asarray(cover.sum(axis=0)).ravel() > 0)
    if mode == "move":
        reach |= np.asarray(exist.sum(axis=0)).ravel() > 0
    live = np.flatnonzero((weight > 0) & ~already & reach)
    base = float(weight[already].sum())
    st = np.flatnonzero(movable) if (mode == "move" and movable is not None) else np.array([], int)
    if J == 0 or k <= 0 or not len(live):
        return Solution([], [], base, True)
    if mode == "move" and len(st) < k:
        raise RecommendError("too_few_stations", {"movable": int(len(st)), "k": k})
    # merge points reached by the same set of ideal points (and stations): same row, summed weight
    cov = cover[:, live].T.tocsr().astype(np.int8)
    ex = exist[st][:, live].T.tocsr().astype(np.int8) if len(st) else None
    keyrows = cov if ex is None else hstack([cov, ex]).tocsr()
    keys = {}
    group = np.empty(len(live), int)
    for r in range(keyrows.shape[0]):
        key = keyrows.indices[keyrows.indptr[r]:keyrows.indptr[r + 1]].tobytes()
        group[r] = keys.setdefault(key, len(keys))
    G = len(keys)
    gw = np.bincount(group, weights=weight[live], minlength=G)
    first = np.zeros(G, int)
    first[group[::-1]] = np.arange(len(live))[::-1]
    cg = cov[first]                                              # G × J
    nz = len(st)
    # variables: x (J ideal points), z (nz stations, move), y (G groups)
    c = np.concatenate([np.zeros(J + nz), -gw])
    # y_g − Σ_j∈N(g) x_j + Σ_s∈S(g) z_s ≤ |S(g)|
    parts = [-cg]
    rhs = np.zeros(G)
    if nz:
        eg = ex[first]
        parts.append(eg)
        rhs = np.asarray(eg.sum(axis=1)).ravel().astype(float)
    parts.append(identity(G, format="csr"))
    A = hstack(parts).tocsr()
    cons = [LinearConstraint(A, -np.inf, rhs)]
    count = np.concatenate([np.ones(J), np.zeros(nz + G)])
    cons.append(LinearConstraint(count[None, :], k, k))
    if nz:
        zc = np.concatenate([np.zeros(J), np.ones(nz), np.zeros(G)])
        cons.append(LinearConstraint(zc[None, :], k, k))
    integrality = np.concatenate([np.ones(J + nz), np.zeros(G)])
    opts = {"time_limit": time_limit} if time_limit else {}
    res = milp(c, constraints=cons, integrality=integrality, bounds=Bounds(0, 1), options=opts)
    if res.x is None:
        raise RecommendError("optimiser_failed", {"message": str(res.message)})
    x = np.round(res.x)
    chosen = [int(j) for j in np.flatnonzero(x[:J] > 0.5)]
    removed = [int(st[i]) for i in np.flatnonzero(x[J:J + nz] > 0.5)]
    # covered weight from the choice itself (not the LP's y)
    have = np.zeros(len(live), bool)
    if chosen:
        have |= np.asarray(cover[chosen][:, live].sum(axis=0)).ravel() > 0
    if mode == "move":
        keep = [i for i in range(exist.shape[0]) if i not in removed]
        if keep:
            have |= np.asarray(exist[keep][:, live].sum(axis=0)).ravel() > 0
    return Solution(chosen, removed, base + float(weight[live][have].sum()), res.status == 0)


# ---- on a scenario -------------------------------------------------------------

def _ideal_points(conn, v: str) -> list[tuple[int, float, float]]:
    return [tuple(r) for r in conn.execute(
        "SELECT id, ST_X(geom), ST_Y(geom) FROM data.ideal_point WHERE data_version = %s ORDER BY id", (v,))]


def recommend(conn, state, s: S.Scenario, service: str, mode: str = "add", k: int = 2, new_crews: int = 1,
              base_crews: dict | None = None) -> dict:
    """The optimal ideal points for `service` under scenario `s`."""
    if service not in compute.SERVICES:
        raise RecommendError("invalid_service", {"service": service})
    if mode not in MODES:
        raise RecommendError("invalid_mode", {"mode": mode})
    r = compute.run(conn, state, s, base_crews=base_crews)
    p = r.params
    g = r.graph if r.graph is not None else state.graph
    snapper = r.additions.snapper if r.additions is not None else state.snapper
    q = compute.points(conn, state, r, s)
    weight = q["present"] if service == "ambulance" else q["residents"]
    limit = p["limit_s"][service]
    turnout = p["turnout_s"][service]
    psnap = snapper.snap_many(q["lon"], q["lat"], p["max_walk"])
    ideal = _ideal_points(conn, state.data_version)
    if not ideal:
        raise RecommendError("no_ideal_points")
    isnap = snapper.snap_many(np.array([i[1] for i in ideal]), np.array([i[2] for i in ideal]), p["max_walk"])
    cover = coverage(g, r.seg_time, isnap, psnap, turnout, limit, p)
    mine = [st for st in r.stations if st.service == service]
    free = np.array([st.crews_free > 0 for st in mine])
    ssnap = [snapper.snap(st.lon, st.lat, p["max_walk"]) if st.crews_free > 0 else None for st in mine]
    existing = coverage(g, r.seg_time, ssnap, psnap, turnout, limit, p) if mine else None
    total = float(np.sum(weight))
    if mode == "redesign":
        k = int(free.sum())
    sol = solve(cover, weight, k, None if mode == "redesign" else existing, free, mode)

    # the changes as a scenario, then KPIs with the full model (rule 2)
    changes = []
    moves = []
    if mode == "move" and sol.removed:
        moves = _pair(sol.removed, sol.chosen, mine, ideal)
    elif mode == "redesign":
        moves = _pair([i for i in range(len(mine)) if free[i]], sol.chosen, mine, ideal)
    moved_to = {j: si for si, j in moves}
    for j in sol.chosen:
        loc = [ideal[j][1], ideal[j][2]]
        if j in moved_to:
            changes.append({"action": "move", "id": mine[moved_to[j]].id, "location": loc})
        else:
            changes.append({"action": "add", "service": service, "location": loc, "crews": new_crews})
    after_s = S.parse({**s.to_json(), "stations": s.to_json()["stations"] + changes})
    before_k = compute.kpis(conn, state, r, s)
    r2 = compute.run(conn, state, after_s, base_crews=base_crews)
    after_k = compute.kpis(conn, state, r2, after_s)
    head = before_k["headline"][service]

    def gain_without(j):
        rest = [c for c in sol.chosen if c != j]
        got = solve_value(cover, existing, weight, rest, sol.removed, mode, free)
        return 100.0 * (sol.covered_weight - got) / total if total else None

    return {
        "service": service, "mode": mode, "k": k, "optimal": sol.optimal,
        "headline": head,
        "stations": [{"ideal_point": ideal[j][0], "location": [ideal[j][1], ideal[j][2]],
                      "moves": mine[moved_to[j]].id if j in moved_to else None,
                      "gain": _r1(gain_without(j))} for j in sol.chosen],
        "before": {head: before_k["city"][service][head],
                   "white_spot_people": before_k["city"]["white_spot_people"]},
        "after": {head: after_k["city"][service][head],
                  "white_spot_people": after_k["city"]["white_spot_people"]},
        "optimiser_value": _r1(100.0 * sol.covered_weight / total) if total else None,
        "scenario_after": after_s.to_json(),
        "changes": changes,                 # one station change per entry of `stations`, in order
    }


# ---- rules 4-5: real spots near each chosen ideal point -----------------------------

def _headline(conn, state, s: S.Scenario, service: str, base_crews) -> tuple[float | None, float]:
    r = compute.run(conn, state, s, base_crews=base_crews)
    k = compute.kpis(conn, state, r, s, rounded=False)
    return k["city"][service][k["headline"][service]], k["city"]["white_spot_people"]


def with_spots(conn, state, s: S.Scenario, out: dict, base_crews: dict | None = None) -> dict:
    """Rule 4: each ideal point is replaced in turn by each of its nearest real
    spots (the other stations stay) and the headline KPI is recalculated; the
    spots are sorted best first. Rule 5: a point with no spot says so. Gains
    are the KPI with that station minus the KPI without it."""
    from pyproj import Transformer
    from sct.data import candidate_sites
    p = s.params()
    svc = out["service"]
    spots = candidate_sites.spots_for(conn, state.data_version, svc,
                                      {"ambulance": p["min_area_ambulance"], "fire": p["min_area_fire"]})
    tf = Transformer.from_crs("EPSG:4326", "EPSG:32634", always_xy=True)
    sx, sy = tf.transform([q["location"][0] for q in spots], [q["location"][1] for q in spots]) if spots else ([], [])
    sx, sy = np.asarray(sx), np.asarray(sy)
    original = s.to_json()["stations"]
    changes = out["changes"]

    def scenario(ch):
        return S.parse({**s.to_json(), "stations": original + ch})

    best_changes = []
    for i, st in enumerate(out["stations"]):
        others = changes[:i] + changes[i + 1:]
        h_all, _ = _headline(conn, state, scenario(changes), svc, base_crews)
        h_without, _ = _headline(conn, state, scenario(others), svc, base_crews)
        st["gain"] = _r1(h_all - h_without)
        x, y = tf.transform(*st["location"])
        d = np.hypot(sx - x, sy - y) if len(spots) else np.array([])
        near = [int(j) for j in np.argsort(d, kind="stable") if d[j] <= p["spot_radius"]][:p["spot_count"]]
        ranked = []
        for j in near:
            ch = dict(changes[i], location=list(spots[j]["location"]))
            h, _ = _headline(conn, state, scenario(changes[:i] + [ch] + changes[i + 1:]), svc, base_crews)
            ranked.append({"id": spots[j]["id"], "kind": spots[j]["kind"], "location": spots[j]["location"],
                           "distance_m": int(np.floor(d[j] + 0.5)), "gain": _r1(h - h_without), "_h": h})
        ranked.sort(key=lambda q: (-q["_h"], q["distance_m"], q["id"]))
        best_changes.append(dict(changes[i], location=list(ranked[0]["location"])) if ranked else changes[i])
        for q in ranked:
            del q["_h"]
        st["spots"] = ranked
        st["no_spot"] = not ranked                                  # rule 5
    h, white = _headline(conn, state, scenario(best_changes), svc, base_crews)
    out["after_spots"] = {out["headline"]: _r1(h), "white_spot_people": int(np.floor(white + 0.5))}
    out["scenario_after_spots"] = scenario(best_changes).to_json()
    return out


def solve_value(cover, existing, weight, chosen, removed, mode, free) -> float:
    """Covered weight of a given choice, as the optimiser counts it."""
    n_pts = cover.shape[1]
    have = np.zeros(n_pts, bool)
    if chosen:
        have |= np.asarray(cover[chosen].sum(axis=0)).ravel() > 0
    if existing is not None and mode != "redesign":
        keep = [i for i in range(existing.shape[0]) if i not in removed and (free is None or free[i])]
        if keep:
            have |= np.asarray(existing[keep].sum(axis=0)).ravel() > 0
    return float(np.asarray(weight, float)[have].sum())


def _pair(stations: list[int], chosen: list[int], mine, ideal) -> list[tuple[int, int]]:
    """Which station goes to which chosen point: the smallest total straight distance."""
    if not stations or not chosen:
        return []
    from pyproj import Transformer
    tf = Transformer.from_crs("EPSG:4326", "EPSG:32634", always_xy=True)
    sx, sy = tf.transform([mine[i].lon for i in stations], [mine[i].lat for i in stations])
    ix, iy = tf.transform([ideal[j][1] for j in chosen], [ideal[j][2] for j in chosen])
    d = np.hypot(np.subtract.outer(sx, ix), np.subtract.outer(sy, iy))
    rows, cols = linear_sum_assignment(d)
    return [(stations[a], chosen[b]) for a, b in zip(rows, cols)]


def _r1(v):
    return None if v is None else float(np.floor(v * 10 + 0.5) / 10)
