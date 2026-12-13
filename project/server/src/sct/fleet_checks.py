"""Independent checks against published city aggregates. No traffic API required."""

import numpy as np
from psycopg.types.json import Jsonb
from sct import compute, scenario as S, fleet, model_settings
from sct.logic import snapping, routing
from sct.station_settings import base_crews
from sct.worker.state import load_state

KEYS = (
    "hospital_share",
    "scene_time_s",
    "handover_s",
    "ambulance_crews_on_duty",
    "ambulance_call_hour_curve",
)


def comparison(value, reference):
    return {
        "model": round(float(value), 3),
        "reference": reference,
        "gap": None if reference is None else round(float(value) - reference, 3),
    }


def distance_table(f):
    """Metres on the fastest directed paths. Recover lengths from the cached time labels."""
    g = f.travel.g
    t = f.travel.seconds
    n = len(f.rows)
    result = np.full((n, n), np.nan)
    valid = np.flatnonzero(np.isfinite(t))
    a, b = g.seg_from[valid], g.seg_to[valid]
    for i, (row, start) in enumerate(zip(f.rows, f.snaps)):
        if not start:
            continue
        # Disconnected components have infinite labels on both ends. Exclude them
        # before subtracting path costs so they never contribute NaNs.
        candidates = valid[np.isfinite(row[b]) & (row[b] > row[a])]
        error = row[g.seg_from[candidates]] + t[candidates] - row[g.seg_to[candidates]]
        edges = candidates[np.abs(error) < 0.002]
        prev = np.arange(g.n_nodes)
        lengths = np.zeros(g.n_nodes)
        prev[g.seg_to[edges]] = g.seg_from[edges]
        lengths[g.seg_to[edges]] = g.length_m[edges]
        for j, cost in snapping.start_seeds(g, start, t, f.travel.p):
            if abs(row[j] - cost) < 0.002:
                prev[j] = j
                lengths[j] = 0
        # Pointer doubling accumulates the whole route without walking each path in Python.
        for _ in range(g.n_nodes.bit_length()):
            if (prev[prev] == prev).all():
                break
            lengths += lengths[prev]
            prev = prev[prev]
        for j, end in enumerate(f.snaps):
            if not end:
                continue
            seconds, via = snapping.arrival(g, end, row, t, f.travel.p)
            if np.isfinite(seconds):
                first = start.f if prev[via] == g.seg_from[start.segment] else 1 - start.f
                last = end.f if via == g.seg_from[end.segment] else 1 - end.f
                result[i, j] = (
                    lengths[via] + first * g.length_m[start.segment] + last * g.length_m[end.segment]
                )
    return result


def estimate(db, state):
    """Monday morning network and population reference. Integrate demand over 24 hour bins."""
    s = S.parse({"time": "2026-12-14T08:00:00+02:00", "weather": "clear"})
    r = compute.run(db, state, s, base_crews=base_crews(db))
    if not r.fleet:
        raise ValueError("Load a version with receiving hospitals and population first")
    f = r.fleet
    p = r.params
    h = f.metrics["homes"]
    a = f.metrics["addresses"]
    target = compute.kpi_base(db, state)["points"]
    snaps = state.snapper.snap_many(target["lon"], target["lat"], p["max_walk"])
    # Travel alone excludes turnout and walking on both ends.
    seeds = [
        routing.Start(str(j), snapping.Snap(x.segment, x.f, 0), 1) for j, x in enumerate(f.snaps[:h]) if x
    ]
    travel = routing.route(r.graph, r.seg_time, seeds, 0, 2400, p)
    times = snapping.arrivals(
        r.graph,
        [snapping.Snap(x.segment, x.f, 0) if x else None for x in snaps],
        travel.node_time,
        r.seg_time,
        p,
    )
    share = 100 * np.average(times <= 480, weights=target["residents"])
    distances = distance_table(f)

    # A sampled demand point on an isolated component has no plausible journey.
    # Average each leg only over finite origin/destination combinations.
    def mean(d, w):
        ok = np.isfinite(d)
        return float(np.sum(d[ok] * w[ok]) / np.sum(w[ok])) if w[ok].sum() else 0.0

    prob = np.array(f.metrics["address_weights"])
    dest = f.metrics["dest"]
    get = snapping.prepare_arrivals(r.graph, f.snaps[a:], r.seg_time, p)
    nearest = np.argmin(np.array([get(row) for row in f.rows[:h]]), axis=0)
    outbound = mean(distances[nearest, np.arange(a, len(f.rows))], prob)
    transfer = mean(distances[a:, h:a], prob[:, None] * dest)
    hospitals = state.hospitals
    trips = p["ambulance_calls_per_year"]

    def evaluate(params):
        transport = params["hospital_share"]
        tied = (
            f.metrics["call_s"]
            + params["scene_time_s"]
            + transport * (f.metrics["hospital_s"] + params["handover_s"])
        )
        duty = params["ambulance_crews_on_duty"]
        back_weight = np.r_[transport * (prob @ dest), (1 - transport) * prob]
        back = 0.0
        for hour_share in params["ambulance_call_hour_curve"]:
            rate = trips * hour_share / 365 / 3600
            busy = min(0.95, rate * tied / duty)
            completed = np.exp(-rate * f.metrics["return_s"][h:] / max(1, duty * (1 - busy)))
            back += hour_share * mean(
                distances[h:, :h] * completed, np.broadcast_to(back_weight[:, None], completed.shape)
            )
        km = trips * (outbound + transport * transfer + back) / 1000
        counts = {
            site["id"]: comparison(trips * transport * w, site["transports"])
            for site, w in zip(hospitals, prob @ dest)
        }
        denominator = sum(x["reference"] or 0 for x in counts.values())
        error = sum(abs(x["gap"] or 0) for x in counts.values()) / max(1, denominator)
        return dict(
            residents_8=comparison(share, 22.6),
            transports=counts,
            annual_km=comparison(km, 2500000),
            score=round((abs(share / 22.6 - 1) + error + abs(km / 2500000 - 1)) / 3, 7),
        )

    return {k: p[k] for k in KEYS}, evaluate


def run(db, version, calibrate=False):
    with model_settings.scope(db):
        params, score = estimate(db, load_state(db, version))
    previous = db.execute(
        "SELECT parameters FROM fleet_calibration WHERE data_version=%s AND kept ORDER BY id DESC LIMIT 1",
        (version,),
    ).fetchone()
    if previous:
        params = previous[0]
    best = score(params)
    baseline = best["score"]
    if calibrate:
        rng = np.random.default_rng(fleet.SEED)
        for _ in range(32):
            proposal = {
                k: float(np.clip(params[k] * rng.uniform(0.8, 1.2), lo, hi))
                for k, lo, hi in zip(KEYS, [0.15, 600, 300, 15], [0.4, 2400, 2700, 50])
            }
            proposal["ambulance_crews_on_duty"] = round(proposal["ambulance_crews_on_duty"])
            curve = params[KEYS[-1]] * rng.uniform(0.8, 1.2, 24)
            proposal[KEYS[-1]] = (curve / curve.sum()).tolist()
            trial = score(proposal)
            if trial["score"] < best["score"]:
                params, best = proposal, trial
        db.execute(
            """INSERT INTO fleet_calibration(data_version,parameters,baseline,score,kept,report)
                    VALUES(%s,%s,%s,%s,%s,%s)""",
            (version, Jsonb(params), baseline, best["score"], best["score"] < baseline, Jsonb(best)),
        )
    history = [
        dict(id=i, started=str(t), score=s, baseline=b, kept=k, parameters=p)
        for i, t, s, b, k, p in db.execute(
            "SELECT id,created_at,score,baseline,kept,parameters FROM fleet_calibration WHERE data_version=%s ORDER BY id",
            (version,),
        )
    ]
    return dict(data_version=version, parameters=params, history=history, **best)
