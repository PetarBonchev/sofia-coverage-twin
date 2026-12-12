"""Residential land use from the OSM extract (future-district/data rule 3, Q7).

Many Sofia buildings are `building=yes`; inside `landuse=residential` the
preset criteria treat them as residential.
"""
from __future__ import annotations

from pathlib import Path

import osmium
import psycopg
from shapely import wkb


def read(path: Path) -> list[tuple[str, str]]:
    """(osm id, WKT) of every `landuse=residential` area."""
    factory = osmium.geom.WKBFactory()
    out = []
    fp = osmium.FileProcessor(str(path)).with_areas().with_filter(osmium.filter.TagFilter(("landuse", "residential")))
    for o in fp:
        if not o.is_area():
            continue
        try:
            shape = wkb.loads(factory.create_multipolygon(o), hex=True)
        except RuntimeError:
            continue
        out.append((f"w{o.orig_id()}" if o.from_way() else f"r{o.orig_id()}", shape.wkt))
    return out


def store(conn: psycopg.Connection, data_version: str, fetch_id: int, areas: list[tuple[str, str]]) -> None:
    conn.execute("DELETE FROM data.landuse WHERE data_version = %s", (data_version,))
    for oid, wkt in areas:
        conn.execute("INSERT INTO data.landuse (data_version, osm_id, kind, geom, fetch_id) "
                     "VALUES (%s, %s, 'residential', ST_Multi(ST_SetSRID(ST_GeomFromText(%s), 4326)), %s)",
                     (data_version, oid, wkt, fetch_id))


def load(conn: psycopg.Connection, data_version: str) -> int:
    row = conn.execute("SELECT path, fetch_id FROM data.osm_extract WHERE data_version = %s",
                       (data_version,)).fetchone()
    if row is None:
        return 0
    areas = read(Path(row[0]))
    store(conn, data_version, row[1], areas)
    conn.commit()
    return len(areas)
