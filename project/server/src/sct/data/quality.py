"""Data quality checks on every load (core/data/quality).

Each check returns a Check with pass, warning or fail and the numbers behind
it. `record` stores them; a fail stops the load (rule 2), which the loaders
and the OSM pipeline do by raising QualityError.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np
import psycopg
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

PASS, WARNING, FAIL = "pass", "warning", "fail"


@dataclass
class Check:
    source: str
    name: str
    result: str
    numbers: dict = field(default_factory=dict)


class QualityError(Exception):
    def __init__(self, checks: list[Check]):
        self.checks = [c for c in checks if c.result == FAIL]
        super().__init__("; ".join(f"{c.source}.{c.name}: {json.dumps(c.numbers, default=str)}" for c in self.checks))


def grade_change(source: str, name: str, now: float, before: float | None, t: dict) -> Check:
    """Change against the previous version: > fail share → fail, > warning share → warning."""
    if not before:
        return Check(source, name, PASS, {"value": now, "previous": before})
    change = abs(now - before) / before
    result = FAIL if change > t["fail"] else WARNING if change > t["warning"] else PASS
    return Check(source, name, result, {"value": now, "previous": before, "change": round(change, 4)})


def grade_below(source: str, name: str, value: float, t: dict, extra: dict | None = None) -> Check:
    result = FAIL if value < t["fail"] else WARNING if value < t["warning"] else PASS
    return Check(source, name, result, {"value": value, **(extra or {})})


# ---- all sources --------------------------------------------------------

def boundary_of(conn: psycopg.Connection, data_version: str | None) -> str | None:
    """Sofia Municipality from the version's OSM extract, else the newest one."""
    row = conn.execute(
        "SELECT ST_AsEWKB(boundary) FROM data.osm_extract WHERE (%s::text IS NULL OR data_version = %s) "
        "ORDER BY data_version DESC LIMIT 1", (data_version, data_version)).fetchone()
    return row[0] if row else None


def geometry(conn, source: str, table: str, where: str, args: tuple, boundary, margin_m: float,
             outside_fail: float) -> Check:
    """Rule 3, all: geometry valid and inside Sofia Municipality with a margin. Features outside fail only
    above a share: ways that cross the border are kept whole, so some always reach past the margin."""
    total, invalid = conn.execute(
        f"SELECT count(*), count(*) FILTER (WHERE NOT ST_IsValid(geom)) FROM {table} WHERE {where}", args).fetchone()
    outside = None
    if boundary is not None:
        outside = conn.execute(
            f"WITH b AS (SELECT ST_Buffer(ST_Transform(ST_GeomFromEWKB(%s), 32634), %s) g) "
            f"SELECT count(*) FROM {table}, b WHERE {where} AND NOT ST_Covers(b.g, ST_Transform(geom, 32634))",
            (boundary, margin_m, *args)).fetchone()[0]
    share = round((outside or 0) / total, 6) if total else 0.0
    bad = invalid or share > outside_fail
    return Check(source, "geometry", FAIL if bad else PASS,
                 {"invalid": invalid, "outside": outside, "outside_share": share})


def provenance(conn, source: str, table: str, where: str, args: tuple) -> Check:
    """Rule 3, all: every value has its source and fetch time."""
    missing = conn.execute(
        f"SELECT count(*) FROM {table} t LEFT JOIN source_fetch f ON f.id = t.fetch_id "
        f"WHERE {where.replace('data_version', 't.data_version').replace('fetch_id =', 't.fetch_id =')} "
        f"AND (f.id IS NULL OR f.fetched_at IS NULL OR f.source IS NULL)", args).fetchone()[0]
    return Check(source, "provenance", FAIL if missing else PASS, {"missing": missing})


# ---- per source ---------------------------------------------------------

def previous_version(conn, data_version: str, table: str) -> str | None:
    row = conn.execute(f"SELECT max(data_version) FROM {table} WHERE data_version < %s", (data_version,)).fetchone()
    return row[0]


def roads(conn, v: str, p: dict) -> list[Check]:
    b = boundary_of(conn, v)
    m = p["quality_area_margin"]
    out = [geometry(conn, "roads", "data.road_segment", "data_version = %s", (v,), b, m, p["quality_outside_share"]),
           geometry(conn, "roads", "data.road_node", "data_version = %s", (v,), b, m, p["quality_outside_share"]),
           provenance(conn, "roads", "data.road_segment", "data_version = %s", (v,))]
    length = lambda ver: conn.execute(
        "SELECT sum(length_m) FROM data.road_segment WHERE data_version = %s", (ver,)).fetchone()[0] or 0.0
    prev = previous_version(conn, v, "data.road_segment")
    out.append(grade_change("roads", "length_change", round(length(v)), round(length(prev)) if prev else None,
                            p["quality_road_length_change"]))
    # share of nodes in the largest connected part (undirected)
    nodes = [r[0] for r in conn.execute("SELECT id FROM data.road_node WHERE data_version = %s", (v,))]
    idx = {n: i for i, n in enumerate(nodes)}
    edges = conn.execute("SELECT from_node, to_node FROM data.road_segment WHERE data_version = %s", (v,)).fetchall()
    if nodes:
        a = np.array([idx[e[0]] for e in edges], dtype=int)
        bb = np.array([idx[e[1]] for e in edges], dtype=int)
        g = coo_matrix((np.ones(len(a)), (a, bb)), shape=(len(nodes), len(nodes)))
        _, labels = connected_components(g, directed=False)
        share = float(np.bincount(labels).max() / len(nodes))
    else:
        share = 0.0
    out.append(grade_below("roads", "largest_component", round(share, 4), p["quality_largest_component_share"],
                           {"nodes": len(nodes)}))
    return out


def buildings(conn, v: str, p: dict) -> list[Check]:
    b = boundary_of(conn, v)
    out = [geometry(conn, "buildings", "data.building", "data_version = %s", (v,), b, p["quality_area_margin"], p["quality_outside_share"]),
           provenance(conn, "buildings", "data.building", "data_version = %s", (v,))]
    count = lambda ver: conn.execute("SELECT count(*) FROM data.building WHERE data_version = %s", (ver,)).fetchone()[0]
    prev = previous_version(conn, v, "data.building")
    out.append(grade_change("buildings", "count_change", count(v), count(prev) if prev else None,
                            p["quality_building_count_change"]))
    return out


def stations(conn, v: str, p: dict) -> list[Check]:
    b = boundary_of(conn, v)
    unmatched = [r[0] for r in conn.execute(
        "SELECT s.name FROM data.station_check c JOIN data.station s ON s.data_version = c.data_version "
        "AND s.id = c.station_id WHERE c.data_version = %s AND c.kind = 'list_only' ORDER BY s.id", (v,))]
    return [geometry(conn, "stations", "data.station", "data_version = %s", (v,), b, p["quality_area_margin"], p["quality_outside_share"]),
            provenance(conn, "stations", "data.station", "data_version = %s", (v,)),
            Check("stations", "unmatched", WARNING if unmatched else PASS, {"unmatched": unmatched})]


def districts(conn, fetch_id: int, p: dict) -> list[Check]:
    n, without = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE residents_2021 IS NULL OR residents_2021 <= 0) "
        "FROM data.district WHERE fetch_id = %s", (fetch_id,)).fetchone()
    ok = n == p["quality_district_count"] and without == 0
    return [geometry(conn, "districts", "data.district", "fetch_id = %s", (fetch_id,), boundary_of(conn, None),
                     p["quality_area_margin"], p["quality_outside_share"]),
            provenance(conn, "districts", "data.district", "fetch_id = %s", (fetch_id,)),
            Check("districts", "count", PASS if ok else FAIL, {"districts": n, "without_count": without})]


def population(conn, fetch_id: int, p: dict) -> list[Check]:
    rows = conn.execute(
        "SELECT d.id, d.name_en, d.residents_2021, coalesce(sum(pp.residents), 0) FROM data.district d "
        "LEFT JOIN data.population_point pp ON pp.district = d.id AND pp.districts_fetch = d.fetch_id "
        "AND pp.fetch_id = %s WHERE d.fetch_id = (SELECT max(districts_fetch) FROM data.population_point "
        "WHERE fetch_id = %s) GROUP BY d.id, d.name_en, d.residents_2021 ORDER BY d.id", (fetch_id, fetch_id)).fetchall()
    off = [{"district": r[1], "nsi": r[2], "points": round(float(r[3]), 2)} for r in rows
           if abs(float(r[3]) - r[2]) > p["quality_population_district_diff"]]
    return [geometry(conn, "population", "data.population_point", "fetch_id = %s", (fetch_id,),
                     boundary_of(conn, None), p["quality_area_margin"], p["quality_outside_share"]),
            provenance(conn, "population", "data.population_point", "fetch_id = %s", (fetch_id,)),
            Check("population", "district_totals", FAIL if off or not rows else PASS,
                  {"districts": len(rows), "off": off})]


def weather(future_hours: int, p: dict) -> list[Check]:
    return [grade_below("weather", "forecast_hours", future_hours, p["quality_forecast_hours"])]


# ---- storing -------------------------------------------------------------

def record(conn, fetch_id: int, data_version: str | None, checks: list[Check]) -> None:
    for c in checks:
        conn.execute(
            "INSERT INTO quality_report (fetch_id, data_version, source, check_name, result, numbers) "
            "VALUES (%s, %s, %s, %s, %s, %s)", (fetch_id, data_version, c.source, c.name, c.result,
                                                json.dumps(c.numbers, default=str)))


def failed(checks: list[Check]) -> bool:
    return any(c.result == FAIL for c in checks)


def reports(conn, data_version: str | None) -> list[dict]:
    """The quality reports of a data version: the newest fetch of each source in it (rule 5)."""
    rows = conn.execute(
        "SELECT q.source, q.check_name, q.result, q.numbers, f.source, q.fetch_id FROM quality_report q "
        "JOIN source_fetch f ON f.id = q.fetch_id "
        "WHERE q.fetch_id IN (SELECT fetch_id FROM data_version_fetch WHERE data_version = %s) "
        "   OR q.data_version = %s "
        "   OR q.fetch_id = (SELECT max(fetch_id) FROM quality_report WHERE source = 'weather') "
        "ORDER BY q.source, q.id", (data_version, data_version)).fetchall()
    return [{"source": r[0], "check": r[1], "result": r[2], "numbers": r[3]} for r in rows]
