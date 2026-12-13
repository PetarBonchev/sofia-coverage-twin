"""Key performance indicators (kpis/logic).

Inputs are first-crew times per point in seconds (np.inf = unreachable).
Rule 2: unreachable and over-cutoff points are not reached and count as the
cutoff in averages and percentiles. Rule 6: rounding happens only in `rounded`.
"""
from __future__ import annotations

import math

import numpy as np

def name(limit_s: float) -> str:
    """Rule 5: the KPI name follows the limit in use (480 s → reached_8)."""
    return f"reached_{limit_s / 60:g}"


def capped(t: np.ndarray, cutoff: float) -> np.ndarray:
    t = np.asarray(t, dtype=float)
    return np.where(np.isfinite(t) & (t <= cutoff), t, cutoff)


def share(t: np.ndarray, w: np.ndarray, limit: float, cutoff: float) -> float | None:
    """% of the weight at points reached within `limit` (rules 1-2)."""
    total = w.sum()
    if total <= 0:
        return None
    ok = np.isfinite(t) & (t <= cutoff) & (t <= limit)
    return 100.0 * w[ok].sum() / total


def average(t: np.ndarray, w: np.ndarray, cutoff: float) -> float | None:
    total = w.sum()
    return None if total <= 0 else float((capped(t, cutoff) * w).sum() / total)


def quantile(t: np.ndarray, w: np.ndarray, cutoff: float, q: float = 0.9) -> float | None:
    """The time within which a share q of the weight is reached."""
    total = w.sum()
    if total <= 0:
        return None
    c = capped(t, cutoff)
    order = np.argsort(c, kind="stable")
    cum = np.cumsum(w[order])
    return float(c[order][np.searchsorted(cum, q * total - 1e-9 * total)])


def service(svc: str, t_people: np.ndarray, weight: np.ndarray, limits: dict, cutoff: float,
            t_buildings: np.ndarray | None = None) -> dict:
    """The KPIs of one service (the table of kpis/logic). Ambulance weighs by
    people present, fire by residents; the caller passes the right weight."""
    out = {}
    if svc == "ambulance":
        for lim in (limits["ambulance"], limits["ambulance_long"]):
            out[name(lim)] = share(t_people, weight, lim, cutoff)
    else:
        out[name(limits["fire"])] = share(t_people, weight, limits["fire"], cutoff)
        tb = np.asarray(t_buildings if t_buildings is not None else [], dtype=float)
        out[f"buildings_{limits['fire'] / 60:g}"] = (
            share(tb, np.ones(len(tb)), limits["fire"], cutoff) if len(tb) else None)
    out["avg_time_s"] = average(t_people, weight, cutoff)
    out["p90_time_s"] = quantile(t_people, weight, cutoff)
    return out


def white_spot(t_amb: np.ndarray, t_fire: np.ndarray, present: np.ndarray, limits: dict, cutoff: float) -> float:
    """People present where ambulance > its limit and fire > its limit."""
    late_a = ~(np.isfinite(t_amb) & (t_amb <= min(limits["ambulance"], cutoff)))
    late_f = ~(np.isfinite(t_fire) & (t_fire <= min(limits["fire"], cutoff)))
    return float(present[late_a & late_f].sum())


def kpis(t_amb: np.ndarray, t_fire: np.ndarray, present: np.ndarray, residents: np.ndarray,
         t_fire_buildings: np.ndarray, limits: dict, cutoff: float) -> dict:
    """The KPIs of one area (the city or a district). Times are at the
    population points, except `t_fire_buildings` at the buildings."""
    return {
        "ambulance": service("ambulance", t_amb, present, limits, cutoff),
        "fire": service("fire", t_fire, residents, limits, cutoff, t_fire_buildings),
        "white_spot_people": white_spot(t_amb, t_fire, present, limits, cutoff),
        "people_present": float(np.sum(present)),
        "residents": float(np.sum(residents)),
    }


def headline(limits: dict) -> dict:
    """Rule 3: one headline KPI per service; never combined (rule 4)."""
    return {"ambulance": name(limits["ambulance"]), "fire": name(limits["fire"])}


def by_area(t_amb, t_fire, present, residents, district, t_fire_b, b_district, limits: dict, cutoff: float,
            districts: list[int]) -> dict:
    """The city and every district. `district` / `b_district`: per point / building, -1 = none."""
    district, b_district = np.asarray(district), np.asarray(b_district)
    out = {"city": kpis(t_amb, t_fire, present, residents, t_fire_b, limits, cutoff), "districts": {}}
    for d in districts:
        m, mb = district == d, b_district == d
        out["districts"][d] = kpis(t_amb[m], t_fire[m], present[m], residents[m], t_fire_b[mb], limits, cutoff)
    out["headline"] = headline(limits)
    return out


def _round(key: str, v):
    """Half up (562.5 s → 563 s)."""
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return v
    if key.startswith(("reached_", "buildings_")):
        return math.floor(v * 10 + 0.5) / 10
    return int(math.floor(v + 0.5))           # times in seconds, people


def rounded(k: dict) -> dict:
    """Rule 6: percentages to 0.1, times (s) and people to whole numbers."""
    out = {}
    for key, v in k.items():
        out[key] = rounded(v) if isinstance(v, dict) else _round(key, v)
    return out


def difference(k: dict, base: dict) -> dict:
    """Rule 7: each KPI minus the baseline's (same structure; None where either is missing)."""
    out = {}
    for key, v in k.items():
        b = base.get(key) if isinstance(base, dict) else None
        if isinstance(v, dict):
            out[key] = difference(v, b or {})
        elif isinstance(v, (int, float)) and isinstance(b, (int, float)):
            out[key] = v - b
        else:
            out[key] = None
    return out


def sampled(result, samples, weights, districts, fire, p):
    """Expected reach and person × snapshot distribution. Bin only for the seconds quantile."""
    limit = p["limit_s"]
    chance = {
        name(l): (samples <= min(l, p["cutoff"])).mean(axis=0)
        for l in (limit["ambulance"], limit["ambulance_long"])
    }
    capped_times = np.minimum(samples, p["cutoff"])
    avg = capped_times.mean(axis=0, dtype=np.float64)
    white = (fire > limit["fire"]) * (1 - chance[name(limit["ambulance"])])
    bins = np.floor(capped_times + 0.5).astype(np.int32)
    for d, area in [(None, result["city"]), *result["districts"].items()]:
        idx = np.arange(len(weights)) if d is None else np.flatnonzero(districts == d)
        w = weights[idx]
        area["white_spot_people"] = float(w @ white[idx])
        if w.sum() <= 0:
            continue
        a = area["ambulance"]
        for key, x in chance.items():
            a[key] = float(100 * (w @ x[idx]) / w.sum())
        a["avg_time_s"] = float(w @ avg[idx] / w.sum())
        hist = np.zeros(int(p["cutoff"]) + 2)
        for i in range(0, len(idx), 2048):
            part = idx[i : i + 2048]
            hist += np.bincount(
                bins[:, part].ravel(), np.tile(weights[part], len(samples)), minlength=len(hist)
            )
        a["p90_time_s"] = float(np.searchsorted(hist.cumsum(), 0.9 * hist.sum() - 1e-7))
