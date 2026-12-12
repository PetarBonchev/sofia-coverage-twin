"""Land use from the OSM extract.

- `residential` (future-district/data rule 3, Q7): many Sofia buildings are
  `building=yes`; inside `landuse=residential` the preset criteria treat them
  as residential.
- `green`: parks and grass, drawn on the base map (core/view/map rule 1).
"""
from __future__ import annotations

from pathlib import Path

import osmium
import psycopg
from shapely import wkb


GREEN = {"leisure": {"park", "garden", "playground"},
         "landuse": {"grass", "meadow", "forest", "recreation_ground", "village_green"},
         "natural": {"wood", "grassland", "scrub"}}


def kind_of(tags) -> str | None:
    if tags.get("natural") == "water" or tags.get("waterway") == "riverbank":
        return "water"
    if tags.get("landuse") == "residential":
        return "residential"
    if any(tags.get(k) in v for k, v in GREEN.items()):
        return "green"
    return None


def read(path: Path) -> list[tuple[str, str, str]]:
    """(osm id, kind, WKT) of every residential and green area."""
    factory = osmium.geom.WKBFactory()
    out = []
    pairs = [("landuse", "residential"), ("natural", "water"), ("waterway", "riverbank")] + [(k, v) for k, vs in GREEN.items() for v in sorted(vs)]
    fp = osmium.FileProcessor(str(path)).with_areas().with_filter(osmium.filter.TagFilter(*pairs))
    for o in fp:
        if not o.is_area():
            continue
        kind = kind_of(o.tags)
        if kind is None:
            continue
        try:
            shape = wkb.loads(factory.create_multipolygon(o), hex=True)
        except RuntimeError:
            continue
        out.append((f"w{o.orig_id()}" if o.from_way() else f"r{o.orig_id()}", kind, shape.wkt))
    return out


def store(conn: psycopg.Connection, data_version: str, fetch_id: int, areas: list[tuple]) -> None:
    conn.execute("DELETE FROM data.landuse WHERE data_version = %s", (data_version,))
    for a in areas:
        oid, kind, wkt = a if len(a) == 3 else (a[0], "residential", a[1])
        conn.execute("INSERT INTO data.landuse (data_version, osm_id, kind, geom, fetch_id) "
                     "VALUES (%s, %s, %s, ST_Multi(ST_SetSRID(ST_GeomFromText(%s), 4326)), %s)",
                     (data_version, oid, kind, wkt, fetch_id))


def load(conn: psycopg.Connection, data_version: str) -> int:
    row = conn.execute("SELECT path, fetch_id FROM data.osm_extract WHERE data_version = %s",
                       (data_version,)).fetchone()
    if row is None:
        return 0
    areas = read(Path(row[0]))
    store(conn, data_version, row[1], areas)
    conn.commit()
    return len(areas)
