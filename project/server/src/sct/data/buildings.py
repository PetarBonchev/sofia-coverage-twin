"""Buildings from OSM: one point per building at its centre (core/data/buildings)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import osmium
import psycopg
from pyproj import Geod
from shapely import wkb

GEOD = Geod(ellps="WGS84")


@dataclass
class Building:
    id: str
    building_type: str
    levels: float | None
    start_date: str | None
    footprint_m2: float
    lon: float
    lat: float


def _levels(v: str | None) -> float | None:
    try:
        return float(v) if v else None
    except ValueError:
        return None


def read(path: Path) -> list[Building]:
    """Rule 1: every OSM building, whatever its type, as one point at its centre."""
    factory = osmium.geom.WKBFactory()
    out = []
    fp = osmium.FileProcessor(str(path)).with_areas().with_filter(osmium.filter.KeyFilter("building"))
    for obj in fp:
        if not obj.is_area():
            continue
        btype = obj.tags.get("building")
        if not btype or btype == "no":
            continue
        try:
            shape = wkb.loads(factory.create_multipolygon(obj), hex=True)
        except RuntimeError:
            continue                      # broken geometry in OSM
        c = shape.centroid
        area = abs(GEOD.geometry_area_perimeter(shape)[0])
        oid = f"w{obj.orig_id()}" if obj.from_way() else f"r{obj.orig_id()}"
        out.append(Building(oid, btype, _levels(obj.tags.get("building:levels")), obj.tags.get("start_date"),
                            round(area, 1), c.x, c.y))
    return out


def store(conn: psycopg.Connection, data_version: str, fetch_id: int, buildings: list[Building]) -> None:
    conn.execute("DELETE FROM data.building WHERE data_version = %s", (data_version,))
    with conn.cursor() as cur, cur.copy(
            "COPY data.building (data_version, id, building_type, levels, start_date, footprint_m2, geom, fetch_id) "
            "FROM STDIN") as cp:
        for b in buildings:
            cp.write_row((data_version, b.id, b.building_type, b.levels, b.start_date, b.footprint_m2,
                          f"SRID=4326;POINT({b.lon} {b.lat})", fetch_id))
    assign_districts(conn, data_version)
    conn.commit()


def assign_districts(conn: psycopg.Connection, data_version: str) -> None:
    """Rule 2: the district the centre falls in; on a border the smaller id
    (core/data/districts rule 4). Outside all districts → NULL."""
    conn.execute(
        """
        UPDATE data.building b SET district = (
            SELECT min(d.id) FROM version_district d
            WHERE d.data_version = b.data_version AND ST_Intersects(d.geom, b.geom))
        WHERE b.data_version = %s
        """,
        (data_version,),
    )


def load(conn: psycopg.Connection, data_version: str) -> int:
    path, fetch_id = conn.execute(
        "SELECT path, fetch_id FROM data.osm_extract WHERE data_version = %s", (data_version,)).fetchone()
    bs = read(Path(path))
    store(conn, data_version, fetch_id, bs)
    return len(bs)
