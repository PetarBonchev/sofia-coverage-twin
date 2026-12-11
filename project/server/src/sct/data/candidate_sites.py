"""Candidate sites: ideal points and real spots (candidate-sites/data)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import osmium
import psycopg
from pyproj import Geod
from shapely import wkb
from shapely.geometry import MultiPolygon

GEOD = Geod(ellps="WGS84")
METRIC = 32634                      # UTM 34N
FREE_LAND = {"brownfield", "greenfield", "construction"}
SPOT_BUILDINGS = {"warehouse", "industrial", "garage", "garages", "retail", "commercial", "hangar", "service"}
NO_MINIMUM = {"station", "hospital", "user"}


def is_exclusion(tags: dict) -> bool:
    """Rule 2: parks, forest, water, wood and protected areas."""
    return (tags.get("leisure") == "park" or tags.get("landuse") == "forest"
            or tags.get("natural") in ("water", "wood") or tags.get("boundary") == "protected_area")


def spot_kind(tags: dict) -> str | None:
    """Rule 3 for OSM areas (buildings come from data.building)."""
    if tags.get("amenity") == "parking" and tags.get("parking") in (None, "surface"):
        return "parking"
    if tags.get("landuse") in FREE_LAND:
        return "free_land"
    if tags.get("amenity") == "hospital":
        return "hospital"
    return None


@dataclass
class Area:
    osm_id: str
    kind: str                       # exclusion | parking | free_land | hospital
    shape: MultiPolygon | None      # None for a node (hospital)
    lon: float
    lat: float
    area_m2: float | None


def read_osm(path: Path) -> list[Area]:
    factory = osmium.geom.WKBFactory()
    out = []
    for o in osmium.FileProcessor(str(path)).with_areas().with_locations():
        tags = dict(o.tags)
        kind = "exclusion" if is_exclusion(tags) else spot_kind(tags)
        if kind is None:
            continue
        if o.is_area():
            try:
                shape = wkb.loads(factory.create_multipolygon(o), hex=True)
            except RuntimeError:
                continue
            c = shape.centroid
            oid = f"w{o.orig_id()}" if o.from_way() else f"r{o.orig_id()}"
            out.append(Area(oid, kind, shape, c.x, c.y, round(abs(GEOD.geometry_area_perimeter(shape)[0]), 1)))
        elif o.is_node() and kind == "hospital":
            out.append(Area(f"n{o.id}", kind, None, o.location.lon, o.location.lat, None))
    return out


def store(conn: psycopg.Connection, data_version: str, fetch_id: int, areas: list[Area], ideal_spacing: float,
          road_types: list[str]) -> None:
    for t in ("candidate_exclusion", "ideal_point", "real_spot"):
        conn.execute(f"DELETE FROM data.{t} WHERE data_version = %s", (data_version,))
    for a in areas:
        if a.kind == "exclusion":
            conn.execute("INSERT INTO data.candidate_exclusion VALUES (%s, %s, ST_SetSRID(ST_GeomFromText(%s), 4326), %s)",
                         (data_version, a.osm_id, a.shape.wkt, fetch_id))
        else:
            conn.execute("INSERT INTO data.real_spot VALUES (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)",
                         (data_version, a.osm_id, a.kind, a.area_m2, a.lon, a.lat, fetch_id))
    # Rule 3: low buildings of the listed types (data.building, same OSM fetch)
    conn.execute(
        """INSERT INTO data.real_spot
           SELECT data_version, id, 'building', footprint_m2, geom, fetch_id FROM data.building
           WHERE data_version = %s AND building_type = ANY(%s) AND (levels IS NULL OR levels <= 2)""",
        (data_version, sorted(SPOT_BUILDINGS)))
    # Rule 3: existing stations of either service
    conn.execute(
        """INSERT INTO data.real_spot
           SELECT data_version, 'station:' || id, 'station', NULL, geom, fetch_id FROM data.station
           WHERE data_version = %s""", (data_version,))
    build_ideal_points(conn, data_version, fetch_id, ideal_spacing, road_types)
    conn.commit()


def build_ideal_points(conn, data_version: str, fetch_id: int, spacing: float, road_types: list[str]) -> None:
    """Rules 1-2: a point every `spacing` metres along the main roads (both
    directions of a street count once), none inside an excluded area."""
    conn.execute(
        f"""
        WITH roads AS (
            SELECT (ST_Dump(ST_LineMerge(ST_Union(ST_Transform(geom, {METRIC}))))).geom AS g
            FROM data.road_segment
            WHERE data_version = %(v)s AND road_type = ANY(%(types)s) AND id %% 2 = 1
        ), pts AS (
            SELECT ST_LineInterpolatePoint(g, LEAST(1.0, k * %(sp)s / ST_Length(g))) AS p
            FROM roads, generate_series(0, floor(ST_Length(g) / %(sp)s)::int) AS k
            WHERE ST_Length(g) > 0
        )
        INSERT INTO data.ideal_point (data_version, id, geom, fetch_id)
        SELECT %(v)s, row_number() OVER (), ST_Transform(p, 4326), %(f)s FROM pts
        WHERE NOT EXISTS (
            SELECT 1 FROM data.candidate_exclusion e
            WHERE e.data_version = %(v)s AND ST_Intersects(e.geom, ST_Transform(pts.p, 4326)))
        """,
        {"v": data_version, "types": road_types, "sp": spacing, "f": fetch_id},
    )


def spots_for(conn: psycopg.Connection, data_version: str, service: str, min_area: dict[str, float]) -> list[dict]:
    """Rules 3-5: real spots a station of `service` can use."""
    minimum = min_area[service]
    rows = conn.execute(
        """
        SELECT id, kind, area_m2, ST_X(geom), ST_Y(geom) FROM data.real_spot s
        WHERE data_version = %(v)s
          AND (kind = ANY(%(free)s) OR area_m2 >= %(min)s)
          AND NOT EXISTS (SELECT 1 FROM spot_edit e WHERE e.action = 'remove' AND e.spot_id = s.id)
        UNION ALL
        SELECT 'user:' || id, 'user', area_m2, ST_X(geom), ST_Y(geom) FROM spot_edit
        WHERE action = 'add'
          AND NOT EXISTS (SELECT 1 FROM spot_edit r WHERE r.action = 'remove' AND r.spot_id = 'user:' || spot_edit.id)
        ORDER BY 1
        """,
        {"v": data_version, "free": sorted(NO_MINIMUM), "min": minimum},
    ).fetchall()
    return [{"id": r[0], "kind": r[1], "area_m2": r[2], "location": [r[3], r[4]]} for r in rows]


def load(conn: psycopg.Connection, data_version: str, params: dict) -> None:
    path, fetch_id = conn.execute(
        "SELECT path, fetch_id FROM data.osm_extract WHERE data_version = %s", (data_version,)).fetchone()
    store(conn, data_version, fetch_id, read_osm(Path(path)), params["ideal_spacing"], params["ideal_road_types"])
