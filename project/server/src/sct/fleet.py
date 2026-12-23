"""Reproducible, directed travel tables and sampled ambulance availability."""

from dataclasses import dataclass
import hashlib
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from sct.logic import dispatch, routing, snapping
from sct.data.population import people_present

SEED = 20261213
ADDRESS_CELLS = 200


def demand(points, s, p, added):
    """Address cells and their weights: the city's, a district's, and the district's share of all people.

    Kept apart so that a district adds calls without moving where the city's own are (rule 5)."""
    xy = np.column_stack((points["lon"], points["lat"]))
    w = people_present(
        points["residents"], points["day_ratio"][:, s.month - 1], s.hour, s.day_type, p["hour_curve"]
    )
    city = _cells(xy, w)
    extra = added.population if added else []
    if not extra:
        return city, _cells(np.empty((0, 2)), np.empty(0)), 0.0
    more = people_present(
        [q["residents"] for q in extra],
        [q["day_ratio"][s.month - 1] for q in extra],
        s.hour,
        s.day_type,
        p["hour_curve"],
    )
    total = np.sum(w) + np.sum(more)
    return city, _cells(np.array([[q["lon"], q["lat"]] for q in extra]), more), float(np.sum(more) / total) if total else 0.0


def _cells(xy, w):
    if not len(w) or np.sum(w) <= 0:
        return np.empty((0, 2)), np.empty(0)
    # Stratified sampling from the actual population cells, preserving repeated draws.
    order = np.lexsort((xy[:, 0], xy[:, 1]))
    pick = np.searchsorted(np.cumsum(w[order]), (np.arange(ADDRESS_CELLS) + 0.5) * w.sum() / ADDRESS_CELLS)
    indices, counts = np.unique(order[pick], return_counts=True)
    return xy[indices], counts / counts.sum()


def hospital_weights(times, shares):
    """Allocate published and unreported mass separately for each patient's location."""
    kernel = 1 / (120 + times)
    known = np.array([s or 0 for s in shares])

    def distribute(weights, mass):
        a = kernel * weights
        return mass * a / np.maximum(a.sum(axis=1, keepdims=True), 1e-20)

    weights = distribute(known, known.sum())
    unknown = known == 0
    if unknown.any():
        nearest = np.argmin(np.where(unknown, times, np.inf), axis=1)
        weights[np.arange(len(times)), nearest] += np.isfinite(times[np.arange(len(times)), nearest]) * max(
            0, 1 - known.sum()
        )
    total = weights.sum(axis=1, keepdims=True)
    return np.divide(weights, total, out=np.full_like(weights, 1 / len(shares)), where=total > 0)


class Travel:
    """One row per start. Reuse unchanged origins when testing a candidate station."""

    def __init__(self, g, seconds, params):
        self.g, self.p, self.seconds = g, params, seconds
        valid = np.isfinite(seconds)
        a, b, w = routing._min_edges(g.seg_from[valid], g.seg_to[valid], np.maximum(seconds[valid], 1e-6))
        self.base = (a, b, w)
        self.rows = {}
        self.targets = {}

    def rows_for(self, snaps, report):
        missing = list(dict.fromkeys(x for x in snaps if x not in self.rows))
        n = self.g.n_nodes
        if missing:
            a, b, w = self.base
            seeds = []
            for i, x in enumerate(missing):
                best = {}
                if x:
                    for node, cost in snapping.start_seeds(self.g, x, self.seconds, self.p):
                        best[node] = min(best.get(node, np.inf), cost)
                seeds.extend((n + i, node, cost) for node, cost in best.items())
            extra = np.array(seeds).reshape(-1, 3)
            size = n + len(missing)
            matrix = csr_matrix(
                (np.r_[w, extra[:, 2]], (np.r_[a, extra[:, 0]], np.r_[b, extra[:, 1]])), shape=(size, size)
            )
            for i in range(0, len(missing), 16):
                batch = missing[i : i + 16]
                dist = dijkstra(matrix, directed=True, indices=np.arange(n + i, n + i + len(batch)))
                for x, row in zip(batch, dist):
                    self.rows[x] = row[:n].astype(np.float32)
                report((i + len(batch)) / len(missing))
        # Keep the working set bounded across searches with many candidate sites.
        if len(self.rows) > 320:
            self.rows = {key: self.rows[key] for key in snaps}
            self.targets.clear()
        return [self.rows[x] for x in snaps]


@dataclass
class Fleet:
    travel: Travel
    locations: np.ndarray
    snaps: list
    names: list
    rows: list
    draws: np.ndarray
    busy: float
    metrics: dict
    dispatches: list
    turnout: float

    def times(self, arrival, cache=None):
        """Project origins onto targets once, then reduce over available origins per draw."""
        active = np.unique(self.draws[self.draws >= 0])
        n = len(arrival(self.rows[0]))
        if cache is not None and len(self.travel.targets) > 320:
            self.travel.targets.clear()
        by_origin = {}
        for i in active:
            key = (cache, self.snaps[i])
            if cache is not None and key in self.travel.targets:
                by_origin[i] = self.travel.targets[key]
            else:
                by_origin[i] = arrival(self.rows[i]).astype(np.float32)
                if cache is not None:
                    self.travel.targets[key] = by_origin[i]
        result = np.full((len(self.draws), n), np.inf, dtype=np.float32)
        for row, draw in zip(result, self.draws):
            for i in np.unique(draw[draw >= 0]):
                np.minimum(row, by_origin[i], out=row)
        result += self.turnout
        return result

    def chance(self, arrival, limit):
        # One bit per snapshot at each origin. A reachable target takes the union.
        masks = np.zeros((len(self.rows), len(self.draws)), dtype=np.uint8)
        a, b = np.nonzero(self.draws >= 0)
        masks[self.draws[a, b], a] = 1
        packed = np.packbits(masks, axis=1)
        n = len(arrival(self.rows[0]))
        result = np.zeros((n, packed.shape[1]), np.uint8)
        for i in np.flatnonzero(masks.any(axis=1)):
            hit = arrival(self.rows[i]) <= limit - self.turnout
            result[hit] |= packed[i]
        count = np.array([x.bit_count() for x in range(256)], dtype=np.uint8)
        return count[result].sum(axis=1) / len(self.draws)


def perimeter(g, dist, limit):
    """Boundary of reachable road nodes in a 100 m display grid, including holes."""
    import shapely
    from shapely.ops import transform
    from sct.areas import _TO_METRIC, _TO_LONLAT

    ok = dist <= limit
    if not ok.any():
        return []
    x, y = _TO_METRIC.transform(g.node_lon[ok], g.node_lat[ok])
    cells = np.unique(np.floor(np.column_stack([x, y]) / 100), axis=0) * 100
    a, b = cells.T
    poly = shapely.coverage_union_all(shapely.box(a, b, a + 100, b + 100))
    return [
        np.round(shapely.get_coordinates(transform(_TO_LONLAT.transform, part)), 6).tolist()
        for part in shapely.get_parts(poly.boundary)
    ]


def send(g, seconds, p, target, locations, snaps, names, draws, need):
    if not need:
        return dispatch.ServiceDispatch()
    limit = p["limit_s"]["ambulance"]
    turnout = p["turnout_s"]["ambulance"]
    starts = [dispatch.StationInput(name, snap, 1) for name, snap in zip(names, snaps)]
    boundary = []
    times = (
        dispatch.times_to(
            g,
            seconds,
            target,
            starts,
            turnout,
            p["cutoff"],
            p,
            node_times=lambda t: boundary.extend(perimeter(g, t, limit)),
        )
        if target
        else []
    )
    values = np.array([t.time_s if t.time_s is not None else np.inf for t in times] or [np.inf] * len(names))
    positions = np.bincount(draws[draws >= 0], minlength=len(names))
    first, full, winners = [], [], []
    missing = []
    for row in draws:
        cost = np.where(row >= 0, values[row], np.inf)
        ids = np.flatnonzero(np.isfinite(cost))
        ids = ids[np.argsort(cost[ids], kind="stable")[:need]]
        missing.append(need - len(ids))
        if len(ids):
            first.append(cost[ids[0]])
            winners.append(row[ids[0]])
            if len(ids) == need:
                full.append(cost[ids[-1]])
            row[ids] = -1
    assigned = []
    if winners:
        i = np.bincount(winners).argmax()
        assigned = [dict(station=names[i], crews=1, arrival_s=times[i].time_s, route=times[i].route)]
    return dict(
        assigned=assigned,
        stations=[],
        missing=int(np.median(missing)),
        first_arrival_s=float(np.median(first)) if first else None,
        full_arrival_s=float(np.median(full)) if full else None,
        chance=sum(t <= limit for t in first) / len(draws),
        missing_chance=np.mean(np.array(missing) > 0),
        perimeter=boundary,
        positions=[
            dict(
                location=locations[i].tolist(),
                share=float(n / positions.sum()),
                within=bool(values[i] <= limit),
            )
            for i, n in enumerate(positions)
            if n
        ],
    )


def simulate(state, g, snapper, seconds, p, s, stations, points, added, report):
    homes = [st for st in stations if st.service == "ambulance"]
    hospitals = state.hospitals or []
    (city, city_prob), (new, new_prob), share = demand(points, s, p, added)
    if not len(city):
        city, city_prob, new, new_prob, share = new, new_prob, city, city_prob, 0.0
    addr, prob = np.vstack([city, new]), np.r_[city_prob * (1 - share), new_prob * share]
    if not len(addr):
        return None
    h = len(homes)
    k = len(hospitals)
    locations = np.array([[x.lon, x.lat] for x in homes] + [x["location"] for x in hospitals] + addr.tolist())
    names = [x.id for x in homes] + [x["id"] for x in hospitals] + [f"cell{i}" for i in range(len(addr))]
    snaps = snapper.snap_many(*locations.T, p["max_walk"])
    key = (
        g is state.graph,
        hashlib.blake2b(seconds, digest_size=16).digest(),
        p["walk_speed"],
        p["max_walk"],
    )
    if not state.travel_cache or state.travel_cache[0] != key or state.travel_cache[1].g is not g:
        state.travel_cache = (key, Travel(g, seconds, p))
    travel = state.travel_cache[1]
    rows = travel.rows_for(snaps, report)
    arrivals = snapping.prepare_arrivals(g, snaps, seconds, p)
    matrix = np.array([arrivals(row) for row in rows])
    capped = np.minimum(matrix, p["cutoff"])
    patient = slice(h + k, None)
    hospital = slice(h, h + k)
    transport = p["hospital_share"] if k else 0
    dest = (
        hospital_weights(matrix[patient, hospital], [x["share"] for x in hospitals])
        if k
        else np.empty((len(addr), 0))
    )
    trip = float(prob @ capped[:h, patient].min(axis=0)) if h else p["cutoff"]
    transfer = float(prob @ (dest * capped[patient, hospital]).sum(axis=1))
    duration = trip + p["scene_time_s"] + transport * (transfer + p["handover_s"])
    calls = p["ambulance_calls_per_year"] / 365 * p["ambulance_call_hour_curve"][s.hour]
    duty = sum(x.crews_total for x in homes)
    busy = min(0.95, calls * duration / 3600 / max(duty, 1))
    rate = calls / (max(1, duty * (1 - busy)) * 3600)
    n = int(p["ambulance_snapshots"])
    draws = []
    for i, home in enumerate(homes):
        # Stable independent streams keep unaffected crews paired across edits.
        seed = int.from_bytes(hashlib.blake2s(home.id.encode(), digest_size=4).digest(), "little")
        rng = np.random.default_rng([SEED, seed])
        extra_rng = np.random.default_rng([SEED, seed, 1])
        for crew in range(home.crews_free):
            a = rng.choice(len(city), size=n, p=city_prob)
            if share:                                  # its own stream: the city's draws stay as they are without it
                there = extra_rng.random(n) < share
                a = np.where(there, len(city) + extra_rng.choice(len(new), size=n, p=new_prob), a)
            origin = h + k + a
            if k:
                choice = (dest[a].cumsum(axis=1) < rng.random((n, 1))).sum(axis=1).clip(max=k - 1)
                origin = np.where(rng.random(n) < transport, h + choice, origin)
            back = rng.random(n) < np.exp(-rate * capped[origin, i])
            draws.append(np.where(rng.random(n) < busy, -1, np.where(back, i, origin)))
    draws = np.array(draws, dtype=int).reshape(-1, n).T.copy()
    dispatches = [
        send(
            g,
            seconds,
            p,
            snapper.snap(*inc.location, p["max_walk"]),
            locations,
            snaps,
            names,
            draws,
            inc.ambulance,
        )
        for inc in s.incidents
    ]
    metrics = dict(
        call_s=trip,
        hospital_s=transfer,
        duration_s=duration,
        return_rate=rate,
        hospital_weights=(prob @ dest).tolist(),
        address_weights=prob.tolist(),
        dest=dest,
        addresses=h + k,
        homes=h,
        return_s=capped[:, :h],
    )
    return Fleet(
        travel, locations, snaps, names, rows, draws, busy, metrics, dispatches, p["turnout_s"]["ambulance"]
    )


def street_chances(r):
    """Two probability layers, indexed like the street time table."""
    g = r.graph
    rev = np.where(g.reverse >= 0, r.seg_time[g.reverse] * 0.5, np.inf)
    front = r.seg_time * 0.5

    def mid(row):
        return np.minimum(row[g.seg_from] + front, row[g.seg_to] + rev)

    return {
        key: dict(
            zip(
                map(str, g.seg_ids.tolist()),
                np.round(r.fleet.chance(mid, r.params["limit_s"][key]), 4).tolist(),
            )
        )
        for key in ("ambulance", "ambulance_long")
    }
