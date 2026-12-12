"""Scenario runs shared by the processes: conditions, incidents, routing."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import psycopg

from sct.station_settings import with_base_crews

from sct import scenario as S
from sct.data import weather
from sct.logic import dispatch as D
from sct.logic import routing as R
from sct.logic import travel_time as tt
from sct.worker.state import State

SERVICES = ("ambulance", "fire")


@dataclass
class Run:
    seg_time: np.ndarray
    conditions: tt.Conditions
    stations: list[S.EffectiveStation]       # after station changes and incidents (free crews)
    dispatches: list[dict]                   # one per incident, in list order
    routing: dict[str, R.Result]
    params: dict
    graph: object = None                     # the scenario's graph (with its additions)
    additions: object = None                 # sct.logic.additions.Applied, or None
    notices: list = None


def resolve_weather(conn: psycopg.Connection, s: S.Scenario, p: dict) -> str:
    return weather.scenario_condition(conn, s.weather, s.time, p)


def run(conn: psycopg.Connection, state: State, s: S.Scenario, report=lambda x: None,
        base_crews: dict[str, int] | None = None) -> Run:
    p = s.params()
    g, snapper, added = state.graph, state.snapper, None
    if s.additions:                           # future-district/data: used like the real network
        from sct.logic import additions as A
        added = A.apply(g, s.additions, state.presets_of(conn), p)
        g, snapper = added.graph, added.snapper
    cond = S.conditions(s, resolve_weather(conn, s, p), g, p, parts=added.parts if added else None)
    seg_time = tt.segment_times(g, cond, p)
    report(0.2)
    stations = S.apply_stations(with_base_crews(state.stations, base_crews or {}), s.stations)
    snaps = {st.id: snapper.snap(st.lon, st.lat, p["max_walk"]) for st in stations}

    # scenarios/data rule 4, dispatch rule 5: incidents in list order, crews become busy
    dispatches = []
    for inc in s.incidents:
        target = snapper.snap(inc.location[0], inc.location[1], p["max_walk"])
        one = {}
        for svc in SERVICES:
            need = getattr(inc, svc)
            starts = [D.StationInput(st.id, snaps[st.id], st.crews_free) for st in stations if st.service == svc]
            d, taken = D.dispatch(g, seg_time, target, starts, need, p["turnout_s"][svc], p["cutoff"], p)
            for st in stations:
                st.crews_free -= taken.get(st.id, 0)
            one[svc] = d
        dispatches.append(one)
    report(0.4)

    routing = {}
    for k, svc in enumerate(SERVICES):
        starts = [R.Start(st.id, snaps[st.id], st.crews_free) for st in stations if st.service == svc]
        routing[svc] = R.route(g, seg_time, starts, p["turnout_s"][svc], p["cutoff"], p)
        report(0.4 + 0.3 * (k + 1))
    return Run(seg_time, cond, stations, dispatches, routing, p, g, added, added.notices if added else [])


def street_times_json(state: State, r: Run, svc: str) -> dict[str, int | None]:
    """{street_id: time_s} with whole seconds; None = over the cutoff or unreachable."""
    g = r.graph if r.graph is not None else state.graph
    t = R.street_times(g, r.routing[svc], r.seg_time)
    cutoff = r.params["cutoff"]
    out = {}
    for sid, v in zip(g.seg_ids.tolist(), t.tolist()):
        out[str(sid)] = int(round(v)) if v <= cutoff else None
    return out
