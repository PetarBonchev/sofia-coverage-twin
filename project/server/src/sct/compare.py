"""Comparing two scenarios (compare/logic).

A is the scenario being looked at, B the one it is compared with; every
difference is A − B. Times not reached (over the cutoff or unreachable)
count as the cutoff, as in the KPIs (kpis/logic rule 2).
"""
from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np

from sct import compute
from sct import scenario as S
from sct.logic import kpis as K
from sct.logic import routing as R
from sct.parameters import DAYS

REFERENCES = ("empty_roads", "now", "rush_hour", "snow")


# ---- rules 3-4: the unchanged twin --------------------------------------------

def twin(a: S.Scenario) -> S.Scenario:
    """B from A: the same `time` and `weather`, nothing else (rule 3).
    Raises `nothing_to_compare` when A has no changes (rule 4)."""
    if not a.has_changes():
        raise S.ScenarioError("nothing_to_compare")
    return S.Scenario(a.time, a.holiday, a.weather)


# ---- rule 5: reference scenarios ------------------------------------------------

def next_weekday_8(now: datetime) -> datetime:
    """The next Monday-Friday 08:00 after `now` (Sofia time)."""
    t = now.astimezone(S.SOFIA).replace(hour=8, minute=0, second=0, microsecond=0)
    if t <= now:
        t += timedelta(days=1)
    while t.weekday() >= 5:
        t += timedelta(days=1)
    return t


def reference_scenarios(now: datetime | None = None) -> dict[str, dict]:
    """The four ready-made scenarios, as scenario JSON."""
    now = (now or datetime.now(S.SOFIA)).astimezone(S.SOFIA)
    t = next_weekday_8(now).isoformat()
    return {
        "empty_roads": {"time": t, "weather": "clear",
                        "parameters": {"city_congestion": {d: [0.0] * 24 for d in DAYS}}},
        "now": {"time": now.replace(minute=0, second=0, microsecond=0).isoformat(), "weather": "live"},
        "rush_hour": {"time": t, "weather": "clear"},
        "snow": {"time": t, "weather": "snow"},
    }


# ---- rule 6: better or worse ----------------------------------------------------

def lower_is_better(key: str) -> bool | None:
    if key.endswith("_time_s") or key == "white_spot_people":
        return True
    if key.startswith(("reached_", "buildings_")):
        return False
    return None                                   # totals (people_present, residents): no judgement


def verdict(key: str, diff: float | None) -> str | None:
    low = lower_is_better(key)
    if diff is None or low is None:
        return None
    if diff == 0:
        return "same"
    return "better" if (diff < 0) == low else "worse"


def kpi_table(a: dict, b: dict) -> dict:
    """Every KPI: value in A, in B, A − B and better / worse, rounded for output
    (kpis/logic rule 6; the verdict comes from the rounded difference)."""
    out = {}
    for key, va in a.items():
        vb = b.get(key) if isinstance(b, dict) else None
        if isinstance(va, dict):
            out[key] = kpi_table(va, vb or {})
        elif isinstance(va, str):
            out[key] = va                          # headline names
        else:
            ra, rb = K._round(key, va), K._round(key, vb)
            diff = None if ra is None or rb is None else (
                round(ra - rb, 1) if isinstance(ra, float) or isinstance(rb, float) else ra - rb)
            out[key] = {"a": ra, "b": rb, "diff": diff, "better": verdict(key, diff)}
    return out


# ---- streets, points, white spots ------------------------------------------------

def _capped_by_id(ids, t, cutoff) -> dict:
    return dict(zip(ids, K.capped(t, cutoff).tolist()))


def time_diff(a: dict, b: dict) -> dict:
    """A − B in whole seconds for every id in both; None where only one has it."""
    out = {}
    for k, ta in a.items():
        tb = b.get(k)
        out[k] = None if tb is None else int(np.floor(ta - tb + 0.5))
    for k in b:
        out.setdefault(k, None)
    return out


SAME_S = 10              # rule 5, small changes: closer than this is the same time
WHITE_CHANGE_MIN = 50    # fewer people than this on a side is not a finding


def white(q: dict, limits: dict, cutoff: float) -> np.ndarray:
    amb, fire = q["time"]["ambulance"], q["time"]["fire"]
    late_a = ~(np.isfinite(amb) & (amb <= min(limits["ambulance"], cutoff)))
    late_f = ~(np.isfinite(fire) & (fire <= min(limits["fire"], cutoff)))
    return late_a & late_f


def white_spot_changes(qa: dict, qb: dict, pa: dict, pb: dict) -> dict:
    """Points that entered the white spots in A (white in A, not in B) or left
    them (white in B, not in A), with their people present. Small changes are left out (rule 5)."""
    wa = dict(zip(qa["id"], white(qa, pa["limit_s"], pa["cutoff"]).tolist()))
    wb = dict(zip(qb["id"], white(qb, pb["limit_s"], pb["cutoff"]).tolist()))
    at_a = {i: (lo, la, p) for i, lo, la, p in zip(qa["id"], qa["lon"], qa["lat"], qa["present"])}
    at_b = {i: (lo, la, p) for i, lo, la, p in zip(qb["id"], qb["lon"], qb["lat"], qb["present"])}

    times = [{svc: _capped_by_id(q["id"], q["time"][svc], p["cutoff"]) for svc in ("ambulance", "fire")}
             for q, p in ((qa, pa), (qb, pb))]

    def moved(i):
        return i not in wa or i not in wb or any(abs(times[0][v][i] - times[1][v][i]) >= SAME_S for v in times[0])

    def side(entries):
        return entries if sum(e["people"] for e in entries) >= WHITE_CHANGE_MIN else []

    def entry(i, where):
        lo, la, p = where[i]
        return {"id": i, "location": [round(float(lo), 7), round(float(la), 7)], "people": int(np.floor(p + 0.5))}

    entered = side([entry(i, at_a) for i, w in wa.items() if w and not wb.get(i, False) and moved(i)])
    left = side([entry(i, at_b) for i, w in wb.items() if w and not wa.get(i, False) and moved(i)])
    return {"entered": entered, "left": left,
            "entered_people": sum(e["people"] for e in entered), "left_people": sum(e["people"] for e in left)}


def compare(conn, a: tuple, b: tuple, base_crews: dict | None = None) -> dict:
    """a, b: (worker State, Scenario). Rule 1: exactly two."""
    out_runs = []
    for state, s in (a, b):
        r = compute.run(conn, state, s, base_crews=base_crews)
        q = compute.points(conn, state, r, s)
        k = compute.kpis(conn, state, r, s, rounded=False, pts=q)
        g = r.graph if r.graph is not None else state.graph
        streets = {svc: _capped_by_id([str(i) for i in g.seg_ids.tolist()],
                                      R.street_times(g, r.routing[svc], r.seg_time), r.params["cutoff"])
                   for svc in compute.SERVICES}
        points = {svc: _capped_by_id(q["id"], q["time"][svc], r.params["cutoff"]) for svc in compute.SERVICES}
        out_runs.append((r, q, k, streets, points))
    (ra, qa, ka, sa, pa), (rb, qb, kb, sb, pb) = out_runs
    return {
        "kpis": kpi_table({"city": ka["city"], "districts": ka["districts"]},
                          {"city": kb["city"], "districts": kb["districts"]}),
        "headline": ka["headline"],
        "street_diff_s": {svc: time_diff(sa[svc], sb[svc]) for svc in compute.SERVICES},
        "point_diff_s": {svc: time_diff(pa[svc], pb[svc]) for svc in compute.SERVICES},
        "white_spots": white_spot_changes(qa, qb, ra.params, rb.params),
        "notices": (ra.notices or []) + (rb.notices or []),
    }
