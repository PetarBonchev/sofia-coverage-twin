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


def resolve_weather(conn: psycopg.Connection, s: S.Scenario, p: dict) -> str:
    return weather.scenario_condition(conn, s.weather, s.time, p)


def run(conn: psycopg.Connection, state: State, s: S.Scenario, report=lambda x: None,
        base_crews: dict[str, int] | None = None) -> Run:
    p = s.params()
    g, snapper, added = state.graph, state.snapper, None
    if s.additions:                           # future-district/data: used like the real network
        added = state.district(conn, s.additions, p)
        g, snapper = added.graph, added.snapper
    cond = S.conditions(s, resolve_weather(conn, s, p), g, p, parts=added.parts if added else None)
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
    for k, svc in enumerate(SERVICES):
        starts = [R.Start(st.id, snaps[st.id], st.crews_free) for st in stations if st.service == svc]
        routing[svc] = R.route(g, seg_time, starts, p["turnout_s"][svc], p["cutoff"], p)
        report(0.4 + 0.3 * (k + 1))
    if fleet:
        # Keep typical times for time-difference maps and exports.
        values = fleet.times(np.asarray)
        mid = len(values) // 2
        values.partition(mid, axis=0)
        routing["ambulance"].node_time = values[mid].copy()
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


def points(conn: psycopg.Connection, state: State, r: Run, s: S.Scenario) -> dict:
    """Every population point and building of a run with its first-crew time
    per service (np.inf = unreachable). Added ones (future-district/data)
    count like real ones; their ids are `add<n>`."""
    from sct.data import population
    p = r.params
    base = kpi_base(conn, state)
    pts, bld = base["points"], base["buildings"]
    ids = [str(i) for i in pts.get("id", range(len(pts["lon"])))]
    lon, lat, res, ratio, dist = pts["lon"], pts["lat"], pts["residents"], pts["day_ratio"], pts["district"]
    blon, blat, bdist = bld["lon"], bld["lat"], bld["district"]
    bid = list(bld.get("id", [str(k) for k in range(len(blon))]))
    btype = list(bld.get("building_type", [None] * len(blon)))
    snapper = state.snapper
    if r.additions is not None:
        snapper = r.additions.snapper
        ap, ab = r.additions.population, r.additions.buildings
        bid += [f"add{k}" for k in range(len(ab))]
        btype += [q["building_type"] for q in ab]
        if ap:
            ids = ids + [f"add{k}" for k in range(len(ap))]
            lon = np.concatenate([lon, [q["lon"] for q in ap]]); lat = np.concatenate([lat, [q["lat"] for q in ap]])
            res = np.concatenate([res, [q["residents"] for q in ap]])
            ratio = np.concatenate([ratio, np.array([q["day_ratio"] for q in ap], dtype=float)])
            dist = np.concatenate([dist, _district_of(conn, state.data_version, [q["lon"] for q in ap],
                                                      [q["lat"] for q in ap])])
        if ab:
            blon = np.concatenate([blon, [q["lon"] for q in ab]]); blat = np.concatenate([blat, [q["lat"] for q in ab]])
            bdist = np.concatenate([bdist, _district_of(conn, state.data_version, [q["lon"] for q in ab],
                                                        [q["lat"] for q in ab])])
    if r.additions is None and base.get("snap_radius") == p["max_walk"]:
        psnap, bsnap = base["snaps"]
    else:
        psnap = snapper.snap_many(lon, lat, p["max_walk"]) if len(lon) else []
        bsnap = snapper.snap_many(blon, blat, p["max_walk"]) if len(blon) else []
        if r.additions is None:
            base["snaps"] = (psnap, bsnap)
            base["snap_radius"] = p["max_walk"]
    present = population.people_present(res, ratio[:, s.month - 1] if len(ratio) else ratio, s.hour, s.day_type,
                                        p["hour_curve"])
    g = r.graph if r.graph is not None else state.graph
    people_times = sn.prepare_arrivals(g, psnap, r.seg_time, p)
    building_times = sn.prepare_arrivals(g, bsnap, r.seg_time, p)
    t = {svc: people_times(r.routing[svc].node_time) for svc in SERVICES}
    bt = {svc: building_times(r.routing[svc].node_time) for svc in SERVICES}
    samples = None
    if r.fleet:
        samples = r.fleet.times(people_times, "people" if not r.additions else None)
        t["ambulance"] = np.median(samples, axis=0)
    tb = bt["fire"]
    return {"samples": samples, "id": ids, "lon": np.asarray(lon, float), "lat": np.asarray(lat, float),
            "present": np.asarray(present, float), "residents": np.asarray(res, float), "district": np.asarray(dist),
            "time": t, "building_fire_time": tb, "building_district": np.asarray(bdist),
            "building_time": bt, "building_id": bid, "building_type": btype,
            "building_lon": np.asarray(blon, float), "building_lat": np.asarray(blat, float),
            "districts": base["districts"]}


def kpis(conn: psycopg.Connection, state: State, r: Run, s: S.Scenario, rounded: bool = True,
         pts: dict | None = None) -> dict:
    """The KPIs of a run for the city and each district, rounded for output (rule 6)."""
    from sct.logic import kpis as K
    q = pts or points(conn, state, r, s)
    k = K.by_area(q["time"]["ambulance"], q["time"]["fire"], q["present"], q["residents"], q["district"],
                  q["building_fire_time"], q["building_district"], r.params["limit_s"], r.params["cutoff"],
                  q["districts"])
    if q.get("samples") is not None:
        K.sampled(k, q["samples"], q["present"], q["district"], q["time"]["fire"], r.params)
    return K.rounded(k) if rounded else k
