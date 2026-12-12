"""population/view: a heat map of people present (or residents), cut into 10 bands.

The population points are laid on the map grid of coverage/view (cells of
`area_cell_m`) and smoothed into a surface. Band edges are quantiles of the
area that has people, fixed per mode and data version, from all hours of the
year (rule 5). Smoothing is linear, so the surface at any hour is a mix of the
smoothed residents and the smoothed day population of the month.
"""
from __future__ import annotations

import base64
from datetime import date, timedelta

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter

from sct import areas
from sct.data import population
from sct.logic import travel_time as tt

BANDS = 10
EMPTY = 65535            # no people: not coloured (rule 5)


def raster(conn, state, pts: dict, cell: float):
    """Residents and residents × day_ratio (12 months) summed per cell."""
    city = areas.boundary(conn, state, state.graph)
    x0, y0, x1, y1 = city.bounds
    nx, ny = max(1, int(np.ceil((x1 - x0) / cell))), max(1, int(np.ceil((y1 - y0) / cell)))
    x, y = areas._TO_METRIC.transform(np.asarray(pts["lon"], float), np.asarray(pts["lat"], float))
    ix = np.floor((x - x0) / cell).astype(int)
    iy = np.floor((y0 + ny * cell - y) / cell).astype(int)             # north first
    ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
    res = np.asarray(pts["residents"], float)
    ratio = np.asarray(pts["day_ratio"], float).reshape(len(res), -1)
    flat = iy[ok] * nx + ix[ok]
    r = np.bincount(flat, weights=res[ok], minlength=nx * ny)
    day = np.stack([np.bincount(flat, weights=(res * ratio[:, m])[ok], minlength=nx * ny) for m in range(12)])
    cx = x0 + (np.arange(nx) + 0.5) * cell
    cy = y0 + ny * cell - (np.arange(ny) + 0.5) * cell
    X, Y = np.meshgrid(cx, cy)
    inside = shapely.contains_xy(city, X.ravel(), Y.ravel())
    xs, ys = [x0, x0 + nx * cell], [y0, y0 + ny * cell]
    corners = [areas._TO_LONLAT.transform(a, b) for a, b in ((xs[0], ys[1]), (xs[1], ys[1]), (xs[1], ys[0]), (xs[0], ys[0]))]
    return r, day, inside, nx, ny, [[round(a, 7), round(b, 7)] for a, b in corners]


def smooth(v: np.ndarray, nx: int, ny: int, sigma: float) -> np.ndarray:
    return gaussian_filter(v.reshape(ny, nx), sigma=sigma, mode="constant").ravel()


def year_weights(hour_curve: list[float]) -> dict[float, float]:
    """Day share → share of the hours of a year (weekdays follow the curve, weekends are 0)."""
    w: dict[float, float] = {}
    for ds in hour_curve:
        w[float(ds)] = w.get(float(ds), 0) + 5 / 7 / 24
    w[0.0] = w.get(0.0, 0) + 2 / 7               # all 24 hours of Saturday and Sunday
    return w


def weighted_edges(values: np.ndarray, weights: np.ndarray, bands: int = BANDS) -> list[float]:
    order = np.argsort(values)
    v, c = values[order], np.cumsum(weights[order])
    c /= c[-1]
    qs = np.linspace(0, 1, bands + 1)
    return [float(v[min(np.searchsorted(c, q), len(v) - 1)]) for q in qs]


def edges(r_s: np.ndarray, day_s: np.ndarray, inside: np.ndarray, p: dict) -> dict:
    """Rule 5: per mode, quantile edges over the cells with people, over all hours of the year."""
    floor = p["population_min"]
    res_cells = r_s[inside & (r_s >= floor)]
    vals, wts = [], []
    for ds, w in year_weights(p["hour_curve"]).items():
        for m in range(12):
            v = (1 - ds) * r_s + ds * day_s[m]
            v = v[inside & (v >= floor)]
            vals.append(v)
            wts.append(np.full(len(v), w / 12 / max(len(v), 1)))      # each hour of the year counts the same
    return {"residents": weighted_edges(res_cells, np.ones(len(res_cells))),
            "present": weighted_edges(np.concatenate(vals), np.concatenate(wts))}


def encode(v: np.ndarray, inside: np.ndarray, floor: float) -> str:
    out = np.full(v.shape, EMPTY, dtype="<u2")
    ok = inside & (v >= floor)
    out[ok] = np.minimum(np.floor(v[ok] * 10 + 0.5), EMPTY - 1).astype("<u2")      # tenths of a person
    return base64.b64encode(out.tobytes()).decode()


def view(conn, state, s, p: dict, base: dict | None = None, edges_cache=None) -> dict:
    """The surface for scenario `s` (rule 1: its month, hour and day type) in both modes."""
    from sct import compute
    pts = (base or compute.kpi_base(conn, state))["points"]
    cell = float(p["area_cell_m"])
    r, day, inside, nx, ny, corners = raster(conn, state, pts, cell)
    sigma = p["population_smooth_cells"]
    r_s = smooth(r, nx, ny, sigma)
    day_s = np.stack([smooth(day[m], nx, ny, sigma) for m in range(12)])
    e = edges_cache() if edges_cache else None
    if e is None:
        e = edges(r_s, day_s, inside, p)
    ds = population.day_share(s.hour, s.day_type, p["hour_curve"])
    present = (1 - ds) * r_s + ds * day_s[s.month - 1]
    return {"width": nx, "height": ny, "cell_m": cell, "corners": corners, "encoding": "uint16-le-base64-tenths",
            "empty": EMPTY, "edges": e, "people": {"present": encode(present, inside, p["population_min"]),
                                                    "residents": encode(r_s, inside, p["population_min"])}}
