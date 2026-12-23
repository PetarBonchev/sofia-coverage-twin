"""One map point, and population in the surrounding 100 m square."""
import numpy as np

from sct import areas, compute
from sct.logic import snapping


def inspect(conn, state, scenario, crews, location, station, report):
    r = compute.run(conn, state, scenario, report, crews)
    snapper = r.additions.snapper if r.additions else state.snapper
    snap = snapper.snap(*location, r.params["max_walk"])
    times = {}
    for svc, route in r.routing.items():
        if svc == "ambulance" and r.fleet and snap:        # from the samples below
            times[svc] = None
            continue
        t = snapping.arrival(r.graph, snap, route.node_time, r.seg_time, r.params)[0] if snap else np.inf
        times[svc] = round(t) if t <= r.params["cutoff"] else None
    x, y = areas._TO_METRIC.transform(*location)
    district = conn.execute(
        "SELECT name_en,name_bg FROM version_district WHERE data_version=%s "
        "AND ST_Covers(geom, ST_SetSRID(ST_Point(%s,%s),4326)) LIMIT 1",
        (state.data_version, *location)).fetchone()
    pts = compute.kpi_base(conn, state)["points"]
    px, py = areas._TO_METRIC.transform(pts["lon"], pts["lat"])
    here = (np.abs(px-x) <= 50) & (np.abs(py-y) <= 50)
    night = pts["residents"][here]
    day = night * pts["day_ratio"][here, scenario.month-1]
    night, day = float(night.sum()), float(day.sum())
    if r.additions:
        for pt in r.additions.population:
            a, b = areas._TO_METRIC.transform(pt["lon"], pt["lat"])
            if max(abs(a-x), abs(b-y)) <= 50:
                night += pt["residents"]
                day += pt["residents"] * pt["day_ratio"][scenario.month-1]
    out = dict(time_s=times, district=district, night=round(night), day=round(day))
    if r.fleet and snap:
        samples = r.fleet.times(snapping.prepare_arrivals(r.graph, [snap], r.seg_time, r.params))[:, 0]
        out["chance"] = {
            k: float(np.mean(samples <= r.params["limit_s"][k])) for k in ("ambulance", "ambulance_long")
        }
        out["p90_s"] = round(float(np.quantile(np.minimum(samples, r.params["cutoff"]), 0.9)))
        median = float(np.median(samples))
        times["ambulance"] = round(median) if median <= r.params["cutoff"] else None
    for st in r.stations:
        if st.id == station:
            route = r.routing[st.service]
            n = 0
            if station in route.stations:
                n = np.count_nonzero((route.node_station == route.stations.index(station)) &
                                     (route.node_time <= r.params["limit_s"][st.service]))
            out.update(nodes=int(n), free=st.crews_free)
    return out
