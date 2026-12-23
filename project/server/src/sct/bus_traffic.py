"""Traffic pattern from archived bus positions (validation/logic rules 2, 3, 6, 7).

python -m sct.bus_traffic <archive.zip> [--out report.json] [--jobs 8]
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime
import json
import zipfile
from zoneinfo import ZoneInfo

import numpy as np

from sct import parameters
from sct.logic import snapping, travel_time as tt

SOFIA = ZoneInfo("Europe/Sofia")
QUIET, HOURS = (5, 22, 23), range(6, 22)
GROUPS = ("weekday", "sat", "sun")
MIN_DT, MAX_DT, MAX_KMH, MAX_SNAP_M, TRIM_M, CELL_M = 30, 120, 100, 25, 200, 200
MIN_QUIET, MIN_HOUR, MIN_PLACES, HOLDOUT = 20, 10, 10, 5
BOUNDS = (.5, 1.5)


def pairs(rows):
    """rows: (vehicle, trip, time, x, y) → arrays t0, dt, x0, y0, x1, y1 of usable consecutive positions."""
    runs = {}
    for vehicle, trip, when, x, y in rows:
        runs.setdefault((vehicle, trip), {})[when] = (x, y)
    out = []
    for run in runs.values():
        t = np.array(sorted(run), float)
        xy = np.array([run[k] for k in sorted(run)])
        gone = np.flatnonzero(np.hypot(*(xy - xy[0]).T) > TRIM_M)
        left = np.flatnonzero(np.hypot(*(xy - xy[-1]).T) > TRIM_M)
        if not len(gone) or not len(left):
            continue
        t, xy = t[gone[0]:left[-1] + 1], xy[gone[0]:left[-1] + 1]
        if len(t) < 2:
            continue
        dt, d = np.diff(t), np.hypot(*np.diff(xy, axis=0).T)
        ok = (dt >= MIN_DT) & (dt <= MAX_DT) & (d / dt * 3.6 <= MAX_KMH)
        out.append(np.column_stack([t[:-1], dt, xy[:-1], xy[1:]])[ok])
    return np.concatenate(out) if out else np.empty((0, 6))


def match(p, snapper, slow):
    """Both ends near a road of one type → place key, type index, distance, seconds per km of the model's empty road."""
    ends = []
    for k in (2, 4):
        pts = snapping.shapely.points(p[:, k], p[:, k + 1])
        (i, j), dist = snapper.tree.query_nearest(pts, return_distance=True, all_matches=False)
        seg = np.full(len(p), -1)
        near = dist <= MAX_SNAP_M
        seg[i[near]] = snapper.indexed[j[near]]
        ends.append(seg)
    a, b = ends
    types = snapper.types
    ok = (a >= 0) & (b >= 0) & (types[a] == types[b])
    p, a, b = p[ok], a[ok], b[ok]
    dx, dy = p[:, 4] - p[:, 2], p[:, 5] - p[:, 3]
    heading = np.round(np.arctan2(dy, dx) / (np.pi / 4)).astype(int) % 8
    mx, my = (p[:, 2] + dx / 2) // CELL_M, (p[:, 3] + dy / 2) // CELL_M
    heading[np.hypot(dx, dy) < 10] = 8        # standing still: no direction, shared out below
    return p, np.column_stack([mx, my, heading, types[a]]).astype(int), np.hypot(dx, dy), (slow[a] + slow[b]) / 2


def give_direction(keys, trip_heading):
    """A standing vehicle takes the direction it last moved in."""
    keys = keys.copy()
    still = keys[:, 2] == 8
    keys[still, 2] = trip_heading[still]
    return keys


def day_table(archive, name, version, database_url):
    """One day's sums per place and hour: samples, seconds, km, model seconds on an empty road."""
    import psycopg
    from sct.logic import graph
    with psycopg.connect(database_url) as db:
        g = graph.load(db, version)
    return table(read_day(archive, name), g, date.fromisoformat(name[:10]))


def read_day(archive, name):
    raw = []
    with zipfile.ZipFile(archive) as z, z.open(name) as f:
        for line in f:
            r = json.loads(line)
            if not r["route_id"].startswith("TM") and r["trip_id"]:
                raw.append((r["vehicle_id"], r["trip_id"], r["vehicle_ts"], r["lon"], r["lat"]))
    x, y = snapping._TO_METRIC.transform([r[3] for r in raw], [r[4] for r in raw])
    return [(r[0], r[1], r[2], a, b) for r, a, b in zip(raw, x, y)]


def table(rows, g, day):
    p = parameters.defaults()
    names = sorted(p["base_speed_kmh"])
    snapper = snapping.Snapper(g)
    snapper.types = np.array([names.index(t if t in names else "other") for t in g.road_type.tolist()])
    slow = np.array([3600 / tt.base_speed(t, v, p) for t, v in zip(g.road_type.tolist(), g.speed_limit_kmh)])
    s = pairs(rows)
    if not len(s):
        return {}
    s, keys, dist, empty = match(s, snapper, slow)
    # rows of one run are consecutive in time order, so the last moving heading before a stop is its direction
    last = np.maximum.accumulate(np.where(keys[:, 2] != 8, np.arange(len(keys)), 0))
    keys = give_direction(keys, keys[last, 2])
    hour = np.array([datetime.fromtimestamp(t, SOFIA).hour for t in s[:, 0] + s[:, 1] / 2])
    group = GROUPS.index("sat" if day.weekday() == 5 else "sun" if day.weekday() == 6 else "weekday")
    out = {}
    uniq, inverse = np.unique(np.column_stack([keys, hour]), axis=0, return_inverse=True)
    sums = [np.bincount(inverse.ravel(), w) for w in (np.ones(len(s)), s[:, 1], dist / 1000, dist / 1000 * empty)]
    for u, *v in zip(uniq.tolist(), *sums):
        out[(*u[:4], group, u[4])] = v
    return out


def place_fold(k):
    return (k[0] * 7 + k[1] * 13 + k[2] * 3 + k[3]) % HOLDOUT


def merge(tables):
    out = {}
    for t in tables:
        for k, v in t.items():
            out[k] = np.add(out.get(k, 0), v)
    return out


def congestion(p, group, hour):
    c = p["city_congestion"]
    days = tt.DAYS[:5] if group == "weekday" else (group,)
    return float(np.mean([c[d][hour] for d in days]))


def compare(sums, p):
    """Rows per road type, day group and hour: observed extra s/km and the model's per unit of road weight."""
    names = sorted(p["base_speed_kmh"])
    quiet = {}
    for (*place, group, hour), v in sums.items():
        if hour in QUIET:
            c = congestion(p, GROUPS[group], hour)
            quiet.setdefault(tuple(place), []).append([*v, v[2] * c])
    quiet = {k: np.sum(v, axis=0) for k, v in quiet.items()}
    cells = {}
    for (*place, group, hour), (n, sec, km, empty) in sums.items():
        q = quiet.get(tuple(place))
        if hour not in HOURS or q is None or q[0] < MIN_QUIET or n < MIN_HOUR or q[2] <= 0 or km <= 0:
            continue
        extra = sec / km - q[1] / q[2]
        unit = empty / km * (congestion(p, GROUPS[group], hour) - q[4] / q[2])
        cells.setdefault((place[3], group, hour), []).append((km, extra, unit))
    rows = []
    for (kind, group, hour), v in sorted(cells.items()):
        if len(v) < MIN_PLACES:
            continue
        km, extra, unit = np.array(v).T
        rows.append(dict(road=names[kind], group=GROUPS[group], hour=hour, places=len(v), km=float(km.sum()),
                         observed=float(np.average(extra, weights=km)), unit=float(np.average(unit, weights=km))))
    return rows


def factor(rows, weights):
    """k: weighted least squares through the origin (rule 3)."""
    w, o, m = (np.array(v) for v in zip(*[(r["km"], r["observed"], r["unit"] * weights[r["road"]]) for r in rows]))
    return float((w * o * m).sum() / (w * m * m).sum())


def error(rows, weights, k):
    return float(np.average([abs(r["observed"] - k * r["unit"] * weights[r["road"]]) for r in rows],
                            weights=[r["km"] for r in rows]))


def fit(rows, weights):
    """Relative road weights, same distance-weighted average, each within BOUNDS of its start (rule 7)."""
    roads = sorted({r["road"] for r in rows if sum(x["road"] == r["road"] for x in rows) >= len(HOURS)})
    raw = {t: factor([r for r in rows if r["road"] == t], {t: 1.0}) for t in roads}
    km = {t: sum(r["km"] for r in rows if r["road"] == t) for t in roads}
    mean = sum(weights[t] * km[t] for t in roads)
    lo, hi = ({t: weights[t] * b for t in roads} for b in BOUNDS)
    a, b = 0.0, 1e6
    for _ in range(100):                      # the scale that keeps the average after clipping
        mid = (a + b) / 2
        got = {t: float(np.clip(raw[t] * mid, lo[t], hi[t])) for t in roads}
        a, b = (mid, b) if sum(got[t] * km[t] for t in roads) < mean else (a, mid)
    return {**weights, **got}


def report(days, p):
    """days: {date: day table}. Fit and judge on every pair of a day fold and a place fold (rule 6)."""
    now, dates = dict(p["road_weight"]), sorted(days)
    parts = {}                                # sums per (day fold, place fold), so each split only adds them up
    for i, d in enumerate(dates):
        for k, v in days[d].items():
            part = parts.setdefault((i % HOLDOUT, place_fold(k)), {})
            part[k] = np.add(part.get(k, 0), v)
    splits = []
    for f in range(HOLDOUT):
        for q in range(HOLDOUT):
            fit_rows = compare(merge(t for (a, b), t in parts.items() if a != f and b != q), p)
            check_rows = compare(parts.get((f, q), {}), p)
            if not fit_rows or not check_rows:
                continue
            new = fit(fit_rows, now)
            splits.append((new, *(error(check_rows, w, factor(fit_rows, w)) for w in (now, new))))
    if not splits:
        raise ValueError("Too few samples for a comparison")
    rows = compare(merge(parts.values()), p)
    new = fit(rows, now)
    before, after = (float(np.mean([s[i] for s in splits])) for i in (1, 2))
    return dict(
        days=len(days), first_day=dates[0], last_day=dates[-1],
        samples=int(sum(v[0] for t in days.values() for v in t.values())),
        km=float(sum(v[2] for t in days.values() for v in t.values())),
        k=factor(rows, now), observed_mean=float(np.average([r["observed"] for r in rows], weights=[r["km"] for r in rows])),
        check_error=dict(current=before, fitted=after, splits=len(splits), fitted_wins=sum(s[2] < s[1] for s in splits)),
        kept=after < before, road_weight=now, fitted_road_weight=new,
        fitted_range={t: [min(s[0][t] for s in splits), max(s[0][t] for s in splits)] for t in now},
        rows=rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive")
    parser.add_argument("--out")
    parser.add_argument("--jobs", type=int, default=8)
    args = parser.parse_args()
    import psycopg
    from sct import settings
    from sct.db.versions import newest_version
    url = settings.database_url()
    with psycopg.connect(url) as db:
        version = newest_version(db)
    with zipfile.ZipFile(args.archive) as z:
        names = sorted(n for n in z.namelist() if n.endswith(".jsonl") and not n.endswith(".polls.jsonl"))
    with ProcessPoolExecutor(args.jobs) as pool:
        futures = {n[:10]: pool.submit(day_table, args.archive, n, version, url) for n in names}
        days = {d: f.result() for d, f in futures.items()}
    out = dict(archive=args.archive.rsplit("/", 1)[-1], data_version=version, **report(days, parameters.defaults()))
    text = json.dumps(out, indent=1)
    if args.out:
        with open(args.out, "w") as f:
            f.write(text + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
