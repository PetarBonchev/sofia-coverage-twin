"""coverage/view rule 2: every point of the map coloured by its time, using the
snapping rule (nearest street time + walking). The map is cut into square cells
of `area_cell_m`; each cell takes the time at its centre."""
from __future__ import annotations

import base64

import numpy as np
import shapely
from pyproj import Transformer
from shapely import wkb

from sct.logic import snapping as sn

METRIC = "EPSG:32634"
_TO_METRIC = Transformer.from_crs("EPSG:4326", METRIC, always_xy=True)
_TO_LONLAT = Transformer.from_crs(METRIC, "EPSG:4326", always_xy=True)

OUTSIDE = 65534          # the cell is outside the city
NOT_REACHED = 65535      # over the cutoff or unreachable: white (core/view/time-scale rule 4)


def boundary(conn, state, g) -> shapely.Geometry:
    """The city in metres: the districts, else the OSM boundary, else the road network's outline."""
    row = conn.execute("SELECT ST_AsBinary(ST_Transform(ST_Union(geom), 32634)) FROM version_district "
                       "WHERE data_version = %s", (state.data_version,)).fetchone()
    if row and row[0]:
        return wkb.loads(bytes(row[0]))
    row = conn.execute("SELECT ST_AsBinary(ST_Transform(boundary, 32634)) FROM data.osm_extract "
                       "WHERE data_version = %s", (state.data_version,)).fetchone()
    if row and row[0]:
        return wkb.loads(bytes(row[0]))
    x, y = _TO_METRIC.transform(g.node_lon, g.node_lat)
    return shapely.convex_hull(shapely.multipoints(np.column_stack([x, y]))).buffer(200)


def encode(t: np.ndarray, inside: np.ndarray, cutoff: float) -> str:
    v = np.full(t.shape, OUTSIDE, dtype="<u2")
    ok = inside & np.isfinite(t) & (t < cutoff)
    v[inside] = NOT_REACHED
    v[ok] = np.floor(t[ok] + 0.5).astype("<u2")
    return base64.b64encode(v.tobytes()).decode()


def decode(s: str) -> np.ndarray:
    return np.frombuffer(base64.b64decode(s), dtype="<u2")


def grid(conn, state, r, services=("ambulance", "fire"), cell_m: float | None = None) -> dict:
    """Times per cell, rows from north to south, each row west to east."""
    p = r.params
    cell = float(cell_m or p["area_cell_m"])
    g = r.graph
    snapper = r.additions.snapper if r.additions is not None else state.snapper
    key = cell, p["max_walk"]
    if r.additions is None and state.grid_cache and state.grid_cache[0] == key:
        _, nx, ny, x0, y0, inside, snaps = state.grid_cache
    else:
        city = boundary(conn, state, g)
        x0, y0, x1, y1 = city.bounds
        nx, ny = max(1, int(np.ceil((x1 - x0) / cell))), max(1, int(np.ceil((y1 - y0) / cell)))
        cx = x0 + (np.arange(nx) + 0.5) * cell
        cy = y0 + ny * cell - (np.arange(ny) + 0.5) * cell          # north first
        X, Y = np.meshgrid(cx, cy)
        X, Y = X.ravel(), Y.ravel()
        inside = shapely.contains_xy(city, X, Y)
        lon, lat = _TO_LONLAT.transform(X[inside], Y[inside])
        snaps = snapper.snap_many(lon, lat, p["max_walk"])
        if r.additions is None:
            state.grid_cache = key, nx, ny, x0, y0, inside, snaps
    out = {}
    arrival = sn.prepare_arrivals(g, snaps, r.seg_time, p)
    for svc in services:
        t = np.full(inside.shape, np.inf)
        t[inside] = arrival(r.routing[svc].node_time)
        out[svc] = encode(t, inside, p["cutoff"])
    chances = {}
    if r.fleet and "ambulance" in services:
        for key in ("ambulance", "ambulance_long"):
            value = np.zeros(len(inside))
            value[inside] = r.fleet.chance(arrival, p["limit_s"][key]) * 10000
            chances[key] = encode(value, inside, 10001)
    xs, ys = [x0, x0 + nx * cell], [y0, y0 + ny * cell]
    corners = [_TO_LONLAT.transform(x, y) for x, y in ((xs[0], ys[1]), (xs[1], ys[1]), (xs[1], ys[0]), (xs[0], ys[0]))]
    return {"cell_m": cell, "width": nx, "height": ny, "crs": METRIC, "origin_m": [x0, y0 + ny * cell],
            "corners": [[round(a, 7), round(b, 7)] for a, b in corners],      # NW, NE, SE, SW (lon, lat)
            "encoding": "uint16-le-base64", "outside": OUTSIDE, "not_reached": NOT_REACHED, "time_s": out,
            "chance_bps": chances}
