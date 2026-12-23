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
from sct.logic import kpis as K
from sct.logic import routing as R
from sct.logic import snapping as sn
from sct.logic.parallel import split_run

MODES = ("add", "move", "redesign")
CHUNK = 64


class RecommendError(Exception):
    def __init__(self, code: str, params: dict | None = None):
        super().__init__(code)
        self.code, self.params = code, params or {}


# ---- coverage ------------------------------------------------------------------

def coverage(g, seg_time: np.ndarray, sources: list[sn.Snap | None], targets: list[sn.Snap | None],
             turnout_s: float, limit: float, p: dict, progress=lambda fraction: None) -> csr_matrix:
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
    arrival = sn.prepare_arrivals(g, targets, seg_time, p)

    def reached(part):
        out = []
        for start in range(0, len(part), CHUNK):
            dist = dijkstra(m, directed=True, indices=n + part[start:start + CHUNK], limit=limit)
            out += [np.flatnonzero(arrival(row[:n]) <= limit) for row in dist]
        return out

    cols = []
    for part in split_run(reached, np.arange(len(sources)), n):
        cols += part
        progress(len(cols) / max(len(sources), 1))
    rows = np.repeat(np.arange(len(cols)), [len(c) for c in cols])
    cols = np.concatenate(cols) if cols else np.array([], int)
    return csr_matrix((np.ones(len(rows), dtype=bool), (rows, cols)), shape=(len(sources), len(targets)))


# ---- the optimiser ------------------------------------------------------------

@dataclass
class Solution:
    chosen: list[int]             # ideal point indices
    removed: list[int]            # existing station indices (move)
    covered_weight: float
    optimal: bool


def promising(cover: csr_matrix, weight: np.ndarray, k: int) -> np.ndarray:
    """The ideal points that can be in a best choice of k, so the program stays small and its answer exact.
    A choice with j covers at most what j covers plus the k − 1 largest covers; when that is less than a choice
    already found (greedy, then swaps), j is out."""
    alone = np.asarray(cover @ weight).ravel()
    reach = np.sort(alone)[::-1][:k - 1].sum()

    def best_with(others: list[int]) -> tuple[int, float]:
        left = weight.copy()
        for j in others:
            left[cover.indices[cover.indptr[j]:cover.indptr[j + 1]]] = 0
        add = np.asarray(cover @ left).ravel()
        j = int(add.argmax())
        return j, float(weight.sum() - left.sum() + add[j])

    chosen, found = [], 0.0
    for _ in range(k):
        j, found = best_with(chosen)
        chosen.append(j)
    for i in range(k):
        j, value = best_with(chosen[:i] + chosen[i + 1:])
        if value > found:
            chosen[i], found = j, value
    return np.flatnonzero(alone + reach >= found * (1 - 1e-9))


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
    keep = np.arange(J)
    if mode != "move" and k < J:          # a moved station also gives up what it covers: no such bound
        keep = promising(cover[:, live], weight[live], k)
        J = len(keep)
    # merge points reached by the same set of ideal points (and stations): same row, summed weight
    cov = cover[keep][:, live].T.tocsr().astype(np.int8)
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
    chosen = [int(keep[j]) for j in np.flatnonzero(x[:J] > 0.5)]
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


def expected_solution(
    conn, state, r, s, mine, ideal, cover, weight, free, mode, k, new_crews, psnap, base_crews, report
):
    """Shortlist by station coverage, then evaluate joint placements on common snapshots."""
    from itertools import combinations, islice
    from math import comb
    from sct import fleet
    from sct.station_settings import allocate, with_base_crews

    movable = list(map(int, np.flatnonzero(free)))
    if mode == "move" and k > len(movable):
        raise RecommendError("too_few_stations", {"movable": len(movable), "k": k})
    p = r.params
    k = min(k, len(ideal))
    if k < 1:
        raise RecommendError("too_few_stations", {"movable": len(movable), "k": k})
    # Spread the shortlist over distinct pockets of demand. Keep small fixture
    # searches exhaustive and bound the count of full-fleet evaluations in Sofia.
    m = min(len(ideal), max(k + p["runner_up_count"], 8))
    while m > k + 1 and comb(m, k) * (comb(len(movable), k) if mode == "move" else 1) > 120:
        m -= 1
    remaining = weight.copy()
    if mode == "add":
        remaining *= 1 - (
            r.fleet.chance(sn.prepare_arrivals(r.graph, psnap, r.seg_time, p), p["limit_s"]["ambulance"])
        )
    shortlist = []
    for _ in range(m):
        score = np.asarray(cover @ remaining).ravel()
        score[shortlist] = -1
        best = int(score.argmax())
        shortlist.append(best)
        remaining[cover[best].indices] *= 0.25
    groupings = [[]] if mode == "add" else [movable] if mode == "redesign" else combinations(movable, k)
    assignments = []
    # A user can add many movable stations. Bound the combination search there too.
    group_count = comb(len(movable), k) if mode == "move" else 1
    max_groups = max(1, 120 // comb(m, k))
    for group in islice(groupings, max_groups):
        for chosen in combinations(shortlist, k):
            assignments.append((list(chosen), list(group)))

    def changes(chosen, group):
        moved = {j: i for i, j in _pair(group, chosen, mine, ideal)}
        return [
            dict(
                location=list(ideal[j][1:]),
                **(
                    dict(action="move", id=mine[moved[j]].id)
                    if j in moved
                    else dict(action="add", service="ambulance", crews=new_crews)
                ),
            )
            for j in chosen
        ]

    snapper = r.additions.snapper if r.additions else state.snapper
    arrival = sn.prepare_arrivals(r.graph, psnap, r.seg_time, p)
    duty = allocate(state.stations, p["ambulance_crews_on_duty"])
    base = with_base_crews(state.stations, {**duty, **(base_crews or {})})
    memo = {}

    def evaluate(ch):
        key = tuple((c.get("id"), tuple(c["location"])) for c in ch)
        if key not in memo:
            sc = S.parse({**s.to_json(), "stations": s.to_json()["stations"] + ch})
            homes = S.apply_stations(base, sc.stations)
            sample = fleet.simulate(
                state,
                r.graph,
                snapper,
                r.seg_time,
                p,
                sc,
                homes,
                compute.kpi_base(conn, state)["points"],
                r.additions,
                lambda _: None,
            )
            times = sample.times(arrival, "people" if not r.additions else None)
            memo[key] = float(weight @ (times <= p["limit_s"]["ambulance"]).mean(axis=0))
        return memo[key]

    best = None
    for i, (chosen, group) in enumerate(assignments):
        ch = changes(chosen, group)
        value = evaluate(ch)
        if best is None or value > best.covered_weight:
            best = Solution(chosen, group, value, len(shortlist) == len(ideal) and group_count <= max_groups)
            selected = ch
        if i % 4 == 0:
            report(0.46 + 0.12 * (i + 1) / len(assignments))
    without = [evaluate(selected[:i] + selected[i + 1 :]) for i in range(k)]
    weakest = int(np.argmax(without))
    gain = [best.covered_weight - x for x in without]
    alternatives = []
    for j in shortlist:
        if j in best.chosen:
            continue
        ch = selected.copy()
        ch[weakest] = dict(ch[weakest], location=list(ideal[j][1:]))
        alternatives.append(
            dict(
                ideal_point=ideal[j][0],
                location=list(ideal[j][1:]),
                people=round(evaluate(ch) - without[weakest]),
                instead_of=ideal[best.chosen[weakest]][0],
                instead_of_people=round(gain[weakest]),
            )
        )
    alternatives.sort(key=lambda x: (-x["people"], x["ideal_point"]))
    return best, gain, alternatives[: p["runner_up_count"]], len(shortlist)


def recommend(conn, state, s: S.Scenario, service: str, mode: str = "add", k: int = 2, new_crews: int = 1,
              base_crews: dict | None = None, report=lambda fraction: None) -> dict:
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
    psnap = q["snaps"]
    ideal = _ideal_points(conn, state.data_version)
    if not ideal:
        raise RecommendError("no_ideal_points")
    isnap = snapper.snap_many(np.array([i[1] for i in ideal]), np.array([i[2] for i in ideal]), p["max_walk"])
    report(.08)
    cover = coverage(g, r.seg_time, isnap, psnap, turnout, limit, p, lambda f: report(.08 + .36 * f))
    mine = [st for st in r.stations if st.service == service]
    free = np.array([st.crews_free > 0 for st in mine])
    ssnap = [snapper.snap(st.lon, st.lat, p["max_walk"]) if st.crews_free > 0 else None for st in mine]
    existing = coverage(g, r.seg_time, ssnap, psnap, turnout, limit, p) if mine else None
    total = float(np.sum(weight))
    if mode == "redesign":
        k = int(free.sum())
    report(.46)
    expected = service == "ambulance" and r.fleet is not None
    if expected:
        sol, gain, alternatives, shortlist_size = expected_solution(
            conn, state, r, s, mine, ideal, cover, weight, free, mode, k, new_crews, psnap, base_crews, report
        )
    else:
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
    after_k = K.rounded(compute.scenario_kpis(conn, state, after_s, base_crews))
    head = before_k["headline"][service]

    def gain_without(j):
        if expected:
            return 100 * gain[sol.chosen.index(j)] / total if total else None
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
        **({"runner_ups": alternatives, "shortlist_size": shortlist_size, "objective": "expected_people"} if expected else {}),
        "_model": None if expected else {"cover": cover, "existing": existing, "weight": np.asarray(weight, float), "free": free,
                   "removed": sol.removed, "chosen": sol.chosen, "ideal": ideal, "mode": mode},
    }


# ---- rules 4-5: real spots near each chosen ideal point -----------------------------

def _headline(conn, state, s: S.Scenario, service: str, base_crews) -> tuple[float | None, float]:
    k = compute.scenario_kpis(conn, state, s, base_crews)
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


# ---- rules 7-10: the explanation -------------------------------------------------------

def _people(conn, state, s: S.Scenario, service: str, base_crews) -> tuple[float, float, dict]:
    """(people reached within the headline limit, white_spot_people, KPIs) with the full model."""
    k = compute.scenario_kpis(conn, state, s, base_crews)
    share = k["city"][service][k["headline"][service]] or 0.0
    total = k["city"]["people_present" if service == "ambulance" else "residents"]
    return share * total / 100.0, k["city"]["white_spot_people"], k


def explain(conn, state, s: S.Scenario, out: dict, base_crews: dict | None = None) -> dict:
    """Rules 7-10 on a recommendation (after `recommend`, optionally `with_spots`)."""
    from sct import compare as C
    p = s.params()
    svc = out["service"]
    original = s.to_json()["stations"]
    changes = out["changes"]
    sc = lambda ch: S.parse({**s.to_json(), "stations": original + ch})
    limit_min = p["limit_s"][svc] / 60

    # rule 7: one at a time, the one that adds the most first
    people0, white0, _ = _people(conn, state, s, svc, base_crews)
    order, taken, gains = list(range(len(changes))), [], []
    reached, white = people0, white0
    while order:
        best = None
        for i in order:
            pe, wh, _ = _people(conn, state, sc([changes[j] for j in taken] + [changes[i]]), svc, base_crews)
            if best is None or pe > best[1] or (pe == best[1] and wh < best[2]):
                best = (i, pe, wh)
        i, pe, wh = best
        gains.append({"station": i, "people": int(np.floor(pe - reached + 0.5)),
                      "white_spot_removed": int(np.floor(white - wh + 0.5))})
        reached, white = pe, wh
        taken.append(i)
        order.remove(i)
    out["gain_order"] = gains

    # rule 8: runner-ups instead of the weakest chosen one (the optimiser's coverage)
    m = out.pop("_model", None)
    out.setdefault("runner_ups", [])
    if m is not None and m["chosen"]:
        cover, existing, w = m["cover"], m["existing"], m["weight"]
        chosen = m["chosen"]
        alone = {j: solve_value(cover, existing, w, chosen, m["removed"], m["mode"], m["free"])
                 - solve_value(cover, existing, w, [c for c in chosen if c != j], m["removed"], m["mode"], m["free"])
                 for j in chosen}
        weakest = min(chosen, key=lambda j: (alone[j], j))
        rest = [c for c in chosen if c != weakest]
        have = np.zeros(cover.shape[1], bool)
        if rest:
            have |= np.asarray(cover[rest].sum(axis=0)).ravel() > 0
        if existing is not None and m["mode"] != "redesign":
            keep = [i for i in range(existing.shape[0]) if i not in m["removed"] and m["free"][i]]
            if keep:
                have |= np.asarray(existing[keep].sum(axis=0)).ravel() > 0
        add = np.asarray(cover[:, ~have] @ w[~have]).ravel()
        add[chosen] = -1
        top = [int(j) for j in np.lexsort((np.arange(len(add)), -add))[:p["runner_up_count"]] if add[j] >= 0]
        ideal = m["ideal"]
        out["runner_ups"] = [{"ideal_point": ideal[j][0], "location": [ideal[j][1], ideal[j][2]],
                              "people": int(np.floor(add[j] + 0.5)),
                              "instead_of": ideal[weakest][0], "instead_of_people": int(np.floor(alone[weakest] + 0.5))}
                             for j in top]

    # rule 9: every KPI before, after and difference (B = the scenario without the recommendation)
    after, before = (compute.scenario_kpis(conn, state, x, base_crews) for x in (sc(changes), s))
    out["kpis"] = C.kpi_table({"city": after["city"], "districts": after["districts"]},
                              {"city": before["city"], "districts": before["districts"]})

    # rule 10: one sentence per station, as translation keys with their numbers
    names = {r[0]: r[1] for r in conn.execute(
        "SELECT id, name_en FROM version_district WHERE data_version = %s", (state.data_version,))}
    text = []
    by_station = {g["station"]: g for g in gains}
    for i, st in enumerate(out["stations"]):
        g = by_station.get(i, {"people": 0, "white_spot_removed": 0})
        place = _district_at(conn, state.data_version, st["location"])
        params = {"place": names.get(place), "district_id": place, "people": g["people"], "minutes": f"{limit_min:g}",
                  "white_spot_removed": g["white_spot_removed"], "service": svc}
        spots = st.get("spots")
        if spots:
            params.update(spot_kind=spots[0]["kind"], spot_distance_m=spots[0]["distance_m"])
            key = "recommend.text.station_spot"
        elif spots is not None:
            key = "recommend.text.station_no_spot"
        else:
            key = "recommend.text.station"
        text.append({"message_key": key, "params": params})
    cut = (white0 - white) / white0 if white0 else None
    summary = {"message_key": "recommend.text.summary",
               "params": {"stations": len(changes), "people": int(np.floor(reached - people0 + 0.5)),
                          "white_spot_removed": int(np.floor(white0 - white + 0.5)),
                          "white_spot_cut_share": None if cut is None else round(cut, 3),
                          "t1_target_share": 0.2, "t1_met": None if cut is None else bool(cut >= 0.2 and len(changes) <= 2)}}
    out["text"] = {"stations": text, "summary": summary}
    return out


def _district_at(conn, v: str, loc) -> int | None:
    row = conn.execute("SELECT id FROM version_district WHERE data_version = %s AND "
                       "ST_Contains(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326)) LIMIT 1", (v, *loc)).fetchone()
    return row[0] if row else None
