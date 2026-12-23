"""Explicit validation runs. See specs/validation/logic and README."""
import argparse
from datetime import datetime
import json
from zoneinfo import ZoneInfo

import numpy as np
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from sct import parameters, settings, model_settings
from sct.db.versions import newest_version
from sct.logic import graph, snapping, travel_time as tt
from sct.logic.routing import _min_edges

SOFIA = ZoneInfo("Europe/Sofia")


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
    parser.add_argument("action", choices=["ambulance-report", "ambulance-calibrate", "report", "calibrate", "history"])
    parser.add_argument("--version")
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
        if not row or not all("real" in t for t in row[0]):
            parser.error("No recorded car drives yet")
        g = graph.load(db, version)
        if args.action == "calibrate":
            out = calibrate(db, version, g, row[0])
        else:
            out = report(measure(g, row[0], kept(db, version)))
            out["history"] = history(db)
        print(json.dumps(out, default=str))


if __name__ == "__main__":
    main()
