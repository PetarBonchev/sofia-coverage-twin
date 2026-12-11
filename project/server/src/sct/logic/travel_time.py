"""Travel time of a segment (core/logic/travel-time/*).

Scalar functions follow the specs one rule at a time; `segment_times` applies
them to every segment of a Graph at once for routing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np

from sct.logic.graph import Graph

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
CLOSED = None


# ---------------------------------------------------------------- base-speed
def base_speed(road_type: str, speed_limit_kmh: float | None, p: dict) -> float:
    """Rules 2-4: the table value, lowered to the limit; unknown types use `other`."""
    table = p["base_speed_kmh"]
    v = table.get(road_type, table["other"])
    if speed_limit_kmh is not None and not np.isnan(speed_limit_kmh) and speed_limit_kmh < v:
        return float(speed_limit_kmh)
    return float(v)


# ---------------------------------------------------------------- intersections
def node_delay(node_type: str, mode: str, p: dict) -> float:
    """Rule 1: fixed delay per node type and vehicle mode. Values the spec
    leaves open (`car` roundabout, crossing, intersection) are an error."""
    v = p["node_delay_s"][mode][node_type]
    if v is None:
        raise ValueError(f"node delay for {mode}/{node_type} is not set")
    return float(v)


# ---------------------------------------------------------------- time-of-day
def day_type(d: date, holiday: bool = False) -> str:
    """scenarios/data rule 1."""
    return "holiday" if holiday else DAYS[d.weekday()]


def season_of(d: date, p: dict) -> str:
    """scenarios/data rule 3, with the date ranges of time-of-day (inclusive,
    a range may wrap over the new year)."""
    md = d.strftime("%m-%d")
    for season, (start, end) in p["season_dates"].items():
        if (start <= md <= end) if start <= end else (md >= start or md <= end):
            return season
    return "normal"


def time_of_day(day: str, hour: int, season: str, road_type: str, p: dict) -> float:
    """Rules 1-5. `holiday` uses the `sun` row."""
    row = "sun" if day == "holiday" else day
    congestion = p["city_congestion"][row][hour]
    weights = p["road_weight"]
    w = weights.get(road_type, weights["other"])
    return 1.0 / (1.0 + congestion * p["season_factor"][season] * w)


# ---------------------------------------------------------------- weather, works
def weather_factor(condition: str, p: dict) -> float:
    return float(p["weather_factor"][condition])


def works_factor(state: str, p: dict) -> float | None:
    """Rules 1-3: none → 1.0, partial → factor, full → closed (None)."""
    if state == "none":
        return 1.0
    if state == "partial":
        return float(p["partial_works_factor"])
    if state == "full":
        return CLOSED
    raise ValueError(state)


# ---------------------------------------------------------------- segment-time
def segment_time(length_m: float, road_type: str, speed_limit_kmh: float | None, contraflow: bool,
                 end_node_type: str, day: str, hour: int, season: str, weather: str, works: str,
                 p: dict, mode: str = "emergency") -> float | None:
    """Rules 1-10 for one segment. None = closed (or not usable in car mode)."""
    wf = works_factor(works, p)
    if wf is CLOSED:
        return CLOSED
    if mode == "car" and contraflow:
        return CLOSED                                   # rule 10
    overspeed = p["overspeed"] if mode == "emergency" else 1.0
    bonus = p["emergency_bonus"] if mode == "emergency" else 1.0
    traffic = min(1.0, time_of_day(day, hour, season, road_type, p) * bonus)
    direction = p["contraflow_factor"] if contraflow else 1.0
    speed = base_speed(road_type, speed_limit_kmh, p) * overspeed * traffic * weather_factor(weather, p) * wf * direction
    return length_m / (speed * 1000 / 3600) + node_delay(end_node_type, mode, p)


@dataclass
class Conditions:
    day: str                       # mon … sun, holiday
    hour: int
    season: str = "normal"
    weather: str = "clear"
    works: dict[int, str] = field(default_factory=dict)   # segment index → partial | full
    mode: str = "emergency"


def expand_works(g: Graph, works: list[tuple[int, str, str]]) -> dict[int, str]:
    """works rule 4: (segment index, partial|full, both|one) → state per segment
    index; `both` also covers the opposite direction."""
    out: dict[int, str] = {}
    for i, state, direction in works:
        targets = [i]
        if direction == "both" and g.reverse[i] >= 0:
            targets.append(int(g.reverse[i]))
        for t in targets:
            if out.get(t) != "full":      # a full closure wins over a narrowing
                out[t] = state
    return out


def segment_times(g: Graph, c: Conditions, p: dict) -> np.ndarray:
    """Every segment's time in seconds; np.inf where closed."""
    mode = c.mode
    types = sorted(set(g.road_type.tolist()))
    base = np.empty(g.n_segments)
    tod = np.empty(g.n_segments)
    for t in types:
        m = g.road_type == t
        base[m] = base_speed(t, None, p)
        tod[m] = time_of_day(c.day, c.hour, c.season, t, p)
    limit = g.speed_limit_kmh
    lower = ~np.isnan(limit) & (limit < base)
    base[lower] = limit[lower]

    overspeed = p["overspeed"] if mode == "emergency" else 1.0
    bonus = p["emergency_bonus"] if mode == "emergency" else 1.0
    traffic = np.minimum(1.0, tod * bonus)
    direction = np.where(g.contraflow, p["contraflow_factor"], 1.0)
    works = np.ones(g.n_segments)
    for i, state in c.works.items():
        f = works_factor(state, p)
        works[i] = 0.0 if f is CLOSED else f
    speed = base * overspeed * traffic * weather_factor(c.weather, p) * works * direction

    end_types = g.node_type[g.seg_to]
    delay = np.zeros(g.n_segments)
    usable = speed > 0
    if mode == "car":
        usable &= ~g.contraflow
    for t in sorted(set(end_types[usable].tolist())):
        delay[end_types == t] = node_delay(t, mode, p)

    with np.errstate(divide="ignore"):
        time = g.length_m / (speed * 1000 / 3600) + delay
    time[~usable] = np.inf
    return time
