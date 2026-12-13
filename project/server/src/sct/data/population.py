"""Population points: residents and people present (core/data/population).

GHS-POP (100 m) and ENACT-POP (1 km, day population per month) are once-only
sources (data-sync/data rule 1). scripts/fetch_population.py keeps the Sofia
cells as CSV in data/population; this module loads them.
"""
from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import numpy as np
import psycopg
from pyproj import Transformer

from sct.db.versions import record_fetch

SOURCE = "population"
DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "population"
GHS = DATA_DIR / "ghs_pop_2020_100m.csv"
ENACT = DATA_DIR / "enact_pop_2011_1km.csv"
ENACT_CELL = 1000.0


class PopulationError(Exception):
    def __init__(self, code: str, params: dict):
        super().__init__(code, params)
        self.code, self.params = code, params


# ---- rules -------------------------------------------------------------

def scale(ghs: np.ndarray, district: np.ndarray, nsi_total: dict[int, float]) -> np.ndarray:
    """Rule 2: residents = ghs_value × nsi_total / ghs_total_in_district."""
    out = np.zeros(len(ghs))
    for d, total in nsi_total.items():
        m = district == d
        s = ghs[m].sum()
        if s > 0:
            out[m] = ghs[m] * total / s
    return out


def day_ratio(day: np.ndarray, residents: np.ndarray) -> np.ndarray:
    """Rule 3: day_population / residents_in_cell, per cell and month. A cell with no
    residents keeps ratio 1 (Q5: ENACT's own night count does not match GHS-POP)."""
    day = np.asarray(day, dtype=float)
    residents = np.asarray(residents, dtype=float)
    if residents.ndim < day.ndim:
        residents = residents[..., None]
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(residents > 0, day / np.where(residents > 0, residents, 1), 1.0)


def day_share(hour: int, day_type: str, hour_curve: list[float]) -> float:
    """Rules 5-7: hour_curve[hour]; 0 at every hour on Saturdays, Sundays and holidays."""
    if day_type in ("sat", "sun", "holiday"):
        return 0.0
    return float(hour_curve[hour])


def people_present(residents, ratio, hour: int, day_type: str, hour_curve: list[float]):
    """Rule 5: residents × (night_share × 1 + day_share × day_ratio)."""
    ds = day_share(hour, day_type, hour_curve)
    return np.asarray(residents) * ((1 - ds) + ds * np.asarray(ratio))


# ---- files -------------------------------------------------------------

def read_ghs(path: Path = GHS) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cell centres (lon, lat) and GHS values."""
    a = np.loadtxt(path, delimiter=",", skiprows=1, ndmin=2)
    lon, lat = Transformer.from_crs("ESRI:54009", 4326, always_xy=True).transform(a[:, 0], a[:, 1])
    return np.asarray(lon), np.asarray(lat), a[:, 2]


def read_enact(path: Path = ENACT) -> dict[tuple[int, int], np.ndarray]:
    """1 km cell (col, row in EPSG:3035) → day population for the 12 months."""
    with open(path, newline="") as f:
        r = csv.reader(f)
        next(r)
        rows = [list(map(float, x)) for x in r]
    a = np.array(rows).reshape(-1, 26)
    keys = zip(np.floor(a[:, 0] / ENACT_CELL).astype(int), np.floor(a[:, 1] / ENACT_CELL).astype(int))
    return {k: a[i, 2:14] for i, k in enumerate(keys)}


def cells_of(lon: np.ndarray, lat: np.ndarray) -> list[tuple[int, int]]:
    x, y = Transformer.from_crs(4326, 3035, always_xy=True).transform(lon, lat)
    return list(zip(np.floor(np.asarray(x) / ENACT_CELL).astype(int), np.floor(np.asarray(y) / ENACT_CELL).astype(int)))


def ratios_at(lon: np.ndarray, lat: np.ndarray, residents: np.ndarray, day: dict) -> np.ndarray:
    """Rules 3-4: each point takes the day_ratio of the 1 km cell it falls in;
    outside every ENACT-POP cell → 1."""
    keys = cells_of(lon, lat)
    in_cell: dict[tuple[int, int], float] = {}
    for k, r in zip(keys, residents):
        in_cell[k] = in_cell.get(k, 0.0) + float(r)
    out = np.ones((len(keys), 12))
    for i, k in enumerate(keys):
        d = day.get(k)
        if d is not None:
            out[i] = day_ratio(d, in_cell[k])
    return out


# ---- load --------------------------------------------------------------

def _districts_fetch(conn: psycopg.Connection) -> int:
    row = conn.execute("SELECT max(id) FROM source_fetch WHERE source = 'districts' AND status = 'ok'").fetchone()
    if row[0] is None:
        raise PopulationError("districts_missing", {})
    return row[0]


def load(conn: psycopg.Connection, fetched_at: datetime, ghs: Path = GHS, enact: Path = ENACT) -> int:
    """Store the population points as a new fetch; versions without one get it."""
    dfetch = _districts_fetch(conn)
    lon, lat, val = read_ghs(ghs)
    conn.execute("CREATE TEMP TABLE pp_in (i integer, lon float8, lat float8) ON COMMIT DROP")
    with conn.cursor().copy("COPY pp_in (i, lon, lat) FROM STDIN") as cp:
        for i in range(len(lon)):
            cp.write_row((i, float(lon[i]), float(lat[i])))
    # rule 1 (and districts rules 4-5): the district the centre falls in, a border → smaller id; outside → dropped
    rows = conn.execute(
        "SELECT p.i, min(d.id) FROM pp_in p JOIN data.district d ON d.fetch_id = %s "
        "AND ST_Intersects(d.geom, ST_SetSRID(ST_MakePoint(p.lon, p.lat), 4326)) GROUP BY p.i ORDER BY p.i",
        (dfetch,)).fetchall()
    idx = np.array([r[0] for r in rows], dtype=int)
    dist = np.array([r[1] for r in rows], dtype=int)
    totals = dict(conn.execute("SELECT id, residents_2021 FROM data.district WHERE fetch_id = %s", (dfetch,)).fetchall())
    res = scale(val[idx], dist, totals)
    ratios = ratios_at(lon[idx], lat[idx], res, read_enact(enact))
    fetch_id = record_fetch(conn, SOURCE, fetched_at, ref=f"{ghs.name} + {enact.name}")
    with conn.cursor().copy(
            "COPY data.population_point (fetch_id, id, district, districts_fetch, ghs_value, residents, day_ratio, geom) "
            "FROM STDIN") as cp:
        for n, i in enumerate(idx):
            arr = "{" + ",".join(f"{v:.5g}" for v in ratios[n]) + "}"
            cp.write_row((fetch_id, n + 1, int(dist[n]), dfetch, float(val[i]), float(res[n]), arr,
                          f"SRID=4326;POINT({lon[i]:.7f} {lat[i]:.7f})"))
    from sct.data import quality
    from sct.parameters import defaults
    checks = quality.population(conn, fetch_id, defaults(conn))
    quality.record(conn, fetch_id, None, checks)
    if quality.failed(checks):
        conn.execute("DELETE FROM data.population_point WHERE fetch_id = %s", (fetch_id,))
        conn.execute("UPDATE source_fetch SET status = 'failed', error = 'quality' WHERE id = %s", (fetch_id,))
        conn.commit()
        raise quality.QualityError(checks)
    conn.execute(
        "INSERT INTO data_version_fetch (data_version, source, fetch_id) "
        "SELECT id, %s, %s FROM data_version v WHERE NOT EXISTS "
        "(SELECT 1 FROM data_version_fetch f WHERE f.data_version = v.id AND f.source = %s)",
        (SOURCE, fetch_id, SOURCE))
    conn.commit()
    return fetch_id


def ensure_loaded(conn: psycopg.Connection, fetched_at: datetime) -> bool:
    """Once-only source: load the bundled files if no population fetch exists yet."""
    if conn.execute("SELECT 1 FROM source_fetch WHERE source = %s AND status = 'ok'", (SOURCE,)).fetchone():
        return False
    load(conn, fetched_at)
    return True


def points(conn: psycopg.Connection, data_version: str) -> dict[str, np.ndarray]:
    """The population points of a data version, ready for snapping (rule 8)."""
    rows = conn.execute(
        "SELECT id, district, residents, day_ratio, ST_X(geom), ST_Y(geom) FROM version_population_point "
        "WHERE data_version = %s ORDER BY id", (data_version,)).fetchall()
    return {
        "id": np.array([r[0] for r in rows], dtype=int),
        "district": np.array([r[1] for r in rows], dtype=int),
        "residents": np.array([r[2] for r in rows]),
        "day_ratio": np.array([r[3] for r in rows], dtype=float).reshape(-1, 12),
        "lon": np.array([r[4] for r in rows]),
        "lat": np.array([r[5] for r in rows]),
    }


def present(pts: dict, month: int, hour: int, day_type: str, hour_curve: list[float]) -> np.ndarray:
    """People present at every point for the scenario's month and hour."""
    return people_present(pts["residents"], pts["day_ratio"][:, month - 1], hour, day_type, hour_curve)
