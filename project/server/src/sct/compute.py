"""Scenario runs shared by the processes: conditions, incidents, routing."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import psycopg

from sct.station_settings import with_base_crews

from sct import scenario as S
from sct.data import weather
from sct.logic import dispatch as D
from sct.logic import routing as R, snapping as sn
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
    fleet: object = None
    key: str = ""


KEEP_RUNS, KEEP_KPIS = 4, 64             # starting values (core/stack rule 7)


def _keep(cache, key, value, size: int):
    cache[key] = value
    cache.move_to_end(key)
    while len(cache) > size:
        cache.popitem(last=False)
    return value


class _Typical(R.Result):
    """The ambulance routing of a fleet: the typical (median) time per node, worked out when it is first read."""

    def __init__(self, r: R.Result, fleet):
        self.__dict__.update({k: v for k, v in vars(r).items() if k != "node_time"}, fleet=fleet)

    def __getattr__(self, name):
        if name != "node_time":
            raise AttributeError(name)
        values = self.fleet.times(np.asarray)
        mid = len(values) // 2
        values.partition(mid, axis=0)
        self.node_time = values[mid].copy()
        return self.node_time


def resolve_weather(conn: psycopg.Connection, s: S.Scenario, p: dict) -> str:
    return weather.scenario_condition(conn, s.weather, s.time, p)


def _key(state: State, s: S.Scenario, condition: str, base_crews: dict | None) -> str:
    return f"{s.key(state.data_version)}:{condition}:{sorted((base_crews or {}).items())}"


def run(conn: psycopg.Connection, state: State, s: S.Scenario, report=lambda x: None,
        base_crews: dict[str, int] | None = None) -> Run:
    """The scenario's run; the last few are kept on the state, so callers must not change what they get."""
    condition = resolve_weather(conn, s, s.params())
    key = _key(state, s, condition, base_crews)
    if key in state.runs:
        state.runs.move_to_end(key)
        report(1.0)
        return state.runs[key]
    r = _run(conn, state, s, report, base_crews, condition)
    r.key = key
    return _keep(state.runs, key, r, KEEP_RUNS)


def _run(conn: psycopg.Connection, state: State, s: S.Scenario, report, base_crews, condition: str) -> Run:
    p = s.params()
    g, snapper, added = state.graph, state.snapper, None
    if s.additions:                           # future-district/data: used like the real network
        added = state.district(conn, s.additions, p)
        g, snapper = added.graph, added.snapper
    cond = S.conditions(s, condition, g, p, parts=added.parts if added else None)
    seg_time = tt.segment_times(g, cond, p)
    report(0.2)
    from sct.station_settings import allocate

    model = bool(state.hospitals) or "ambulance_crews_on_duty" in s.parameters
    duty = allocate(state.stations, p["ambulance_crews_on_duty"]) if model else {}
    stations = S.apply_stations(with_base_crews(state.stations, {**duty, **(base_crews or {})}), s.stations)
    fleet = None
    if model:
        from sct.fleet import simulate

        fleet = simulate(
            state,
            g,
            snapper,
            seg_time,
            p,
            s,
            stations,
            kpi_base(conn, state)["points"],
            added,
            lambda f: report(0.2 + 0.18 * f),
        )
    snaps = {st.id: snapper.snap(st.lon, st.lat, p["max_walk"]) for st in stations}

    # scenarios/data rule 4, dispatch rule 5: incidents in list order, crews become busy
    dispatches = []
    for inc in s.incidents:
        target = snapper.snap(inc.location[0], inc.location[1], p["max_walk"])
        one = {}
        for svc in SERVICES:
            if svc == "ambulance" and fleet:
                one[svc] = fleet.dispatches[len(dispatches)]
                continue
            need = getattr(inc, svc)
            starts = [D.StationInput(st.id, snaps[st.id], st.crews_free) for st in stations if st.service == svc]
            d, taken = D.dispatch(g, seg_time, target, starts, need, p["turnout_s"][svc], p["cutoff"], p)
            for st in stations:
                st.crews_free -= taken.get(st.id, 0)
            one[svc] = d
        dispatches.append(one)
    report(0.4)

    routing = {}
    edges = fleet.travel.base if fleet else R.drive_edges(g, seg_time)
    for k, svc in enumerate(SERVICES):
        starts = [R.Start(st.id, snaps[st.id], st.crews_free) for st in stations if st.service == svc]
        routing[svc] = R.route(g, seg_time, starts, p["turnout_s"][svc], p["cutoff"], p, edges)
        report(0.4 + 0.3 * (k + 1))
    if fleet:
        routing["ambulance"] = _Typical(routing["ambulance"], fleet)       # for time-difference maps and exports
    return Run(seg_time, cond, stations, dispatches, routing, p, g, added, added.notices if added else [], fleet)


def street_times_json(state: State, r: Run, svc: str) -> dict[str, int | None]:
    """{street_id: time_s} with whole seconds; None = over the cutoff or unreachable."""
    g = r.graph if r.graph is not None else state.graph
    t = R.street_times(g, r.routing[svc], r.seg_time)
    cutoff = r.params["cutoff"]
    out = {}
    for sid, v in zip(g.seg_ids.tolist(), t.tolist()):
        out[str(sid)] = int(round(v)) if v <= cutoff else None
    return out


# ---------------------------------------------------------------- KPIs (kpis/logic)
def kpi_base(conn: psycopg.Connection, state: State) -> dict:
    """Population points, buildings and districts of the data version, with
    their snaps to the real network; kept on the state (one per data version)."""
    if state.kpi is None:
        from sct.data import population
        pts = population.points(conn, state.data_version)
        b = conn.execute("SELECT ST_X(geom), ST_Y(geom), coalesce(district, -1), id, building_type FROM data.building "
                         "WHERE data_version = %s ORDER BY id", (state.data_version,)).fetchall()
        bld = {"lon": np.array([r[0] for r in b]), "lat": np.array([r[1] for r in b]),
               "district": np.array([r[2] for r in b], dtype=int), "id": [r[3] for r in b],
               "building_type": [r[4] for r in b]}
        districts = [r[0] for r in conn.execute(
            "SELECT id FROM version_district WHERE data_version = %s ORDER BY id", (state.data_version,))]
        state.kpi = {"points": pts, "buildings": bld, "districts": districts}
    return state.kpi


def _district_of(conn: psycopg.Connection, data_version: str, lon: list, lat: list) -> list[int]:
    if not lon:
        return []
    rows = conn.execute(
        "SELECT coalesce((SELECT d.id FROM version_district d WHERE d.data_version = %s "
        "AND ST_Contains(d.geom, ST_SetSRID(ST_MakePoint(q.x, q.y), 4326)) LIMIT 1), -1) "
        "FROM unnest(%s::float8[], %s::float8[]) WITH ORDINALITY AS q(x, y, n) ORDER BY q.n",
        (data_version, lon, lat)).fetchall()
    return [r[0] for r in rows]


def targets(conn: psycopg.Connection, state: State, additions, max_walk: float) -> dict:
    """Every population point and building with its snap, the added ones (future-district/data) after the real
    ones with ids `add<n>`. Kept for the last walk radius: with the base data, or with the additions."""
    base = kpi_base(conn, state)
    kept = base.get("targets") if additions is None else additions.targets
    if kept and kept[0] == max_walk:
        return kept[1]
    pts, bld = base["points"], base["buildings"]
    n = len(bld["lon"])
    q = {"id": [str(i) for i in pts.get("id", range(len(pts["lon"])))], "lon": pts["lon"], "lat": pts["lat"],
         "residents": pts["residents"], "day_ratio": pts["day_ratio"], "district": pts["district"],
         "building_lon": bld["lon"], "building_lat": bld["lat"], "building_district": bld["district"],
         "building_id": list(bld.get("id", [str(k) for k in range(n)])),
         "building_type": list(bld.get("building_type", [None] * n))}
    snapper = state.snapper
    if additions is not None:
        snapper = additions.snapper
        ap, ab = additions.population, additions.buildings

        def join(key, values):
            if len(values):
                q[key] = np.concatenate([q[key], values])
        q["building_id"] += [f"add{k}" for k in range(len(ab))]
        q["building_type"] += [x["building_type"] for x in ab]
        q["id"] += [f"add{k}" for k in range(len(ap))]
        for key, rows in (("", ap), ("building_", ab)):
            lon, lat = [x["lon"] for x in rows], [x["lat"] for x in rows]
            join(key + "lon", lon)
            join(key + "lat", lat)
            join(key + "district", _district_of(conn, state.data_version, lon, lat))
        join("residents", [x["residents"] for x in ap])
        join("day_ratio", np.array([x["day_ratio"] for x in ap], dtype=float))
    for key in ("", "building_"):
        lon, lat = q[key + "lon"], q[key + "lat"]
        q[key + "snaps"] = snapper.snap_many(lon, lat, max_walk) if len(lon) else sn.Snaps()
    if additions is None:
        base["targets"] = max_walk, q
    else:
        additions.targets = max_walk, q
    return q


def points(conn: psycopg.Connection, state: State, r: Run, s: S.Scenario) -> dict:
    """Every population point and building of a run (`targets`) with its first-crew time per service
    (np.inf = unreachable)."""
    from sct.data import population
    p = r.params
    q = targets(conn, state, r.additions, p["max_walk"])
    ratio = q["day_ratio"]
    present = population.people_present(q["residents"], ratio[:, s.month - 1] if len(ratio) else ratio, s.hour,
                                        s.day_type, p["hour_curve"])
    g = r.graph if r.graph is not None else state.graph
    people_times = sn.prepare_arrivals(g, q["snaps"], r.seg_time, p)
    building_times = sn.prepare_arrivals(g, q["building_snaps"], r.seg_time, p)
    t = {"fire": people_times(r.routing["fire"].node_time)}
    samples = None
    if r.fleet:
        samples = r.fleet.times(people_times, "people" if not r.additions else None)
        t["ambulance"] = np.median(samples, axis=0)
    else:
        t["ambulance"] = people_times(r.routing["ambulance"].node_time)
    return {**q, "samples": samples, "lon": np.asarray(q["lon"], float), "lat": np.asarray(q["lat"], float),
            "present": np.asarray(present, float), "residents": np.asarray(q["residents"], float),
            "district": np.asarray(q["district"]), "time": t,
            "building_time": lambda svc: building_times(r.routing[svc].node_time),
            "building_district": np.asarray(q["building_district"]),
            "districts": kpi_base(conn, state)["districts"]}


def kpis(conn: psycopg.Connection, state: State, r: Run, s: S.Scenario, rounded: bool = True,
         pts: dict | None = None) -> dict:
    """The KPIs of a run for the city and each district, rounded for output (rule 6)."""
    from sct.logic import kpis as K
    if r.key and r.key in state.kpis:
        k = state.kpis[r.key]
        return K.rounded(k) if rounded else k
    q = pts or points(conn, state, r, s)
    k = K.by_area(q["time"]["ambulance"], q["time"]["fire"], q["present"], q["residents"], q["district"],
                  q["building_time"]("fire"), q["building_district"], r.params["limit_s"], r.params["cutoff"],
                  q["districts"])
    if q.get("samples") is not None:
        K.sampled(k, q["samples"], q["present"], q["district"], q["time"]["fire"], r.params)
    if r.key:
        _keep(state.kpis, r.key, k, KEEP_KPIS)
    return K.rounded(k) if rounded else k


def scenario_kpis(conn: psycopg.Connection, state: State, s: S.Scenario, base_crews: dict | None = None) -> dict:
    """The unrounded KPIs of a scenario, without running it again when they are known."""
    known = state.kpis.get(_key(state, s, resolve_weather(conn, s, s.params()), base_crews))
    return known or kpis(conn, state, run(conn, state, s, base_crews=base_crews), s, rounded=False)
