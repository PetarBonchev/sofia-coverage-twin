"""Explicit validation runs. See specs/validation/logic and README."""
import argparse
from datetime import UTC, date, datetime, time, timedelta
import json
import os
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import numpy as np
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from sct import parameters, settings, model_settings
from sct.data.population import points
from sct.db.versions import newest_version
from sct.logic import graph, snapping, travel_time as tt
from sct.logic.routing import _min_edges

SOFIA = ZoneInfo("Europe/Sofia")


def plan(pts, day, count=100):
    if day.weekday() > 4 or count < 2:
        raise ValueError("Choose a workday and at least two pairs")
    p = parameters.defaults()
    lo, hi = p["validation_pair_distance_m"]
    rng = np.random.default_rng(42)
    weights = np.asarray(pts["residents"], float)
    x, y = snapping._TO_METRIC.transform(pts["lon"], pts["lat"])
    pairs = {}
    for i, j in rng.choice(len(weights), size=(count * 100, 2), p=weights / weights.sum()):
        if lo <= np.hypot(x[i]-x[j], y[i]-y[j]) <= hi:
            pairs[i, j] = None
        if len(pairs) == count:
            break
    if len(pairs) != count:
        raise ValueError("Insufficient eligible population pairs")
    def at(i):
        return [float(pts["lon"][i]), float(pts["lat"][i])]
    return [dict(start=at(i), end=at(j), check=k % 5 == 0,
                 departure=datetime.combine(day, time.fromisoformat(hour), SOFIA).isoformat())
            for k, (i, j) in enumerate(pairs) for _, hour in p["validation_departures"]]


def request_body(trip):
    def point(ll):
        return {"location": {"latLng": {"latitude": ll[1], "longitude": ll[0]}}}
    when = datetime.fromisoformat(trip["departure"]).astimezone(UTC)
    return dict(origin=point(trip["start"]), destination=point(trip["end"]), travelMode="DRIVE",
                routingPreference="TRAFFIC_AWARE", departureTime=when.isoformat().replace("+00:00", "Z"))


def request_route(trip, key):
    req = Request("https://routes.googleapis.com/directions/v2:computeRoutes",
                  data=json.dumps(request_body(trip)).encode(),
                  headers={"Content-Type": "application/json", "X-Goog-Api-Key": key,
                           "X-Goog-FieldMask": "routes.duration"})
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def collect(db, version, trips):
    key = os.getenv("GOOGLE_ROUTES_API_KEY")
    if not key:
        raise ValueError("GOOGLE_ROUTES_API_KEY is missing")
    db.execute("INSERT INTO validation_sample VALUES (%s,%s) ON CONFLICT DO NOTHING", (version, Jsonb(trips)))
    db.commit()
    for trip in trips:
        if "real" in trip:
            continue
        row = db.execute("""INSERT INTO validation_usage VALUES (date_trunc('month', now())::date, 1)
            ON CONFLICT (month) DO UPDATE SET attempts=validation_usage.attempts+1
            WHERE validation_usage.attempts < 330 RETURNING attempts""").fetchone()
        db.commit()  # count failed requests too
        if not row:
            raise ValueError("Monthly validation budget exhausted")
        answer = request_route(trip, key)
        if not answer.get("routes"):
            raise ValueError("No route returned, sample is incomplete")
        real = float(answer["routes"][0]["duration"].removesuffix("s"))
        if not np.isfinite(real) or real <= 0:
            raise ValueError("Invalid driving duration")
        trip["real"] = real
        db.execute("UPDATE validation_sample SET trips=%s WHERE data_version=%s", (Jsonb(trips), version))
        db.commit()


def measure(g, trips, overrides):
    """One directed matrix per hour. Use partial segments, no walk or turnout."""
    p = parameters.resolve(overrides)
    snapper = snapping.Snapper(g)
    groups = {}
    for trip in trips:
        when = datetime.fromisoformat(trip["departure"]).astimezone(SOFIA)
        groups.setdefault(when, []).append(trip)
    rows = []
    for when, group in groups.items():
        cond = tt.Conditions(tt.day_type(when.date()), when.hour, tt.season_of(when.date(), p), mode="car")
        seconds = tt.segment_times(g, cond, p)
        ok = np.isfinite(seconds)
        a, b, w = _min_edges(g.seg_from[ok], g.seg_to[ok], seconds[ok])
        matrix = csr_matrix((w, (a, b)), shape=(g.n_nodes, g.n_nodes))
        for t in group:
            s, end = [snapper.snap(*t[k], np.inf) for k in ("start", "end")]
            seeds = snapping.start_seeds(g, snapping.Snap(s.segment, s.f, 0), seconds, p)
            best = np.inf
            if seeds:
                nodes, initial = zip(*seeds)
                dist = dijkstra(matrix, indices=list(nodes), directed=True)
                times = (dist + np.array(initial)[:, None]).min(axis=0)
                final = snapping.Snap(end.segment, end.f, 0)
                best = snapping.arrival(g, final, times, seconds, p)[0]
                if s.segment == end.segment:
                    delta = end.f - s.f
                    seg = s.segment if delta >= 0 else g.reverse[s.segment]
                    if seg >= 0 and np.isfinite(seconds[seg]):
                        best = min(best, abs(delta) * seconds[seg])
            valid = np.isfinite(best)
            rows.append(dict(hour=when.strftime("%H:%M"), road=str(g.road_type[s.segment]),
                             ours=float(best) if valid else None, real=t["real"], check=t["check"],
                             error=abs(float(best) - t["real"]) / t["real"] if valid else None))
    return rows


def summary(rows):
    errors = [r["error"] for r in rows if r["error"] is not None]
    return dict(n=len(rows), unreachable=len(rows)-len(errors),
                median=float(np.median(errors)) if errors else None,
                p90=float(np.percentile(errors, 90)) if errors else None)


def report(rows):
    def groups(key):
        return {k: summary([r for r in rows if r[key] == k]) for k in sorted({r[key] for r in rows})}
    return {**summary(rows), "by_hour": groups("hour"), "by_road": groups("road"),
            "check": summary([r for r in rows if r["check"]]), "trips": rows}


def fit(g, rows, score=measure):
    """A fixed budget of joint bounded proposals, scored only on fitting trips."""
    base = parameters.defaults()
    names = ("base_speed_kmh", "road_weight", "season_factor")
    def candidate(values):
        it = iter(values.tolist())
        out = {k: {name: v * next(it) for name, v in base[k].items()} for k in names}
        scale = next(it)
        out["city_congestion"] = {day: [v * scale for v in curve] for day, curve in base["city_congestion"].items()}
        return out
    rng = np.random.default_rng(42)
    best = np.ones(1 + sum(len(base[k]) for k in names))
    loss = summary(score(g, rows, candidate(best)))["median"]
    if loss is None:
        raise ValueError("No reachable fitting trips")
    for step in (.15, .08, .04):
        for _ in range(6):
            proposal = np.clip(best + rng.normal(0, step, len(best)), .7, 1.3)
            error = summary(score(g, rows, candidate(proposal)))["median"]
            if error is not None and error < loss:
                loss, best = error, proposal
    return candidate(best)


def kept(db, version):
    row = db.execute("SELECT parameters FROM calibration_run WHERE data_version=%s AND kept "
                     "ORDER BY id DESC LIMIT 1", (version,)).fetchone()
    return row[0] if row else {}


def history(db):
    with db.cursor(row_factory=dict_row) as cur:
        return cur.execute("SELECT * FROM calibration_run ORDER BY id").fetchall()


def calibrate(db, version, g, trips, fitter=fit, score=measure):
    fitting = [t for t in trips if not t["check"]]
    check = [t for t in trips if t["check"]]
    params = fitter(g, fitting)
    def loss(rows, values):
        error = summary(score(g, rows, values))["median"]
        if error is None:
            raise ValueError("No reachable trips in split")
        return error
    fit_error, check_error = loss(fitting, params), loss(check, params)
    previous = loss(check, kept(db, version))
    with db.cursor(row_factory=dict_row) as cur:
        return cur.execute("""INSERT INTO calibration_run
            (data_version, parameters, fit_error, check_error, previous_error, kept)
            VALUES (%s,%s,%s,%s,%s,%s) RETURNING *""",
            (version, Jsonb(params), fit_error, check_error, previous, check_error < previous)).fetchone()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["ambulance-report", "ambulance-calibrate", "plan", "collect", "report", "calibrate", "history"])
    parser.add_argument("--version")
    parser.add_argument("--date", type=date.fromisoformat, help="future Sofia workday")
    args = parser.parse_args()
    with psycopg.connect(settings.database_url()) as db, model_settings.scope(db):
        if args.action == "history":
            print(json.dumps(history(db), default=str))
            return
        if not db.execute("SELECT pg_try_advisory_lock(71003)").fetchone()[0]:
            parser.error("A validation command is already running")
        version = args.version or newest_version(db)
        if args.action.startswith("ambulance-"):
            from sct.fleet_checks import run
            print(json.dumps(run(db, version, args.action == "ambulance-calibrate"), ensure_ascii=False, indent=2))
            return
        row = db.execute("SELECT trips FROM validation_sample WHERE data_version=%s", (version,)).fetchone()
        if args.action in ("plan", "collect"):
            day = args.date or (datetime.now(SOFIA).date() + timedelta(days=7))
            if not args.date:
                while day.weekday() > 4:
                    day += timedelta(days=1)
            if row and args.date and any("real" not in t for t in row[0]):
                if day.weekday() > 4:
                    parser.error("Choose a workday")
                for t in row[0]:
                    if "real" not in t:
                        hour = time.fromisoformat(t["departure"][11:16])
                        t["departure"] = datetime.combine(day, hour, SOFIA).isoformat()
            trips = row[0] if row else plan(points(db, version), day, parameters.defaults()["validation_pairs"])
            if args.action == "collect":
                if any("real" not in t and datetime.fromisoformat(t["departure"]) <= datetime.now(UTC) for t in trips):
                    parser.error("A pending departure has expired")
                collect(db, version, trips)
            print(json.dumps(trips))
            return
        if not row or not all("real" in t for t in row[0]):
            parser.error("Collect the full sample first")
        g = graph.load(db, version)
        if args.action == "calibrate":
            out = calibrate(db, version, g, row[0])
        else:
            out = report(measure(g, row[0], kept(db, version)))
            out["history"] = history(db)
        print(json.dumps(out, default=str))


if __name__ == "__main__":
    main()
