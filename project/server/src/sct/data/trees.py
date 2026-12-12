"""Trees from the OSM extract (`natural=tree` points), for the 3D view (core/view/map rule 2)."""
from __future__ import annotations

from pathlib import Path

import osmium
import psycopg


def read(path: Path) -> list[tuple[str, float, float]]:
    """(osm id, lon, lat) of every tree point."""
    fp = osmium.FileProcessor(str(path), osmium.osm.NODE).with_filter(osmium.filter.TagFilter(("natural", "tree")))
    return [(f"n{o.id}", o.location.lon, o.location.lat) for o in fp if o.is_node() and o.location.valid()]


def store(conn: psycopg.Connection, data_version: str, fetch_id: int, trees: list[tuple[str, float, float]]) -> None:
    conn.execute("DELETE FROM data.tree WHERE data_version = %s", (data_version,))
    with conn.cursor() as cur, cur.copy("COPY data.tree (data_version, osm_id, geom, fetch_id) FROM STDIN") as cp:
        for oid, lon, lat in trees:
            cp.write_row((data_version, oid, f"SRID=4326;POINT({lon} {lat})", fetch_id))


def load(conn: psycopg.Connection, data_version: str) -> int:
    row = conn.execute("SELECT path, fetch_id FROM data.osm_extract WHERE data_version = %s",
                       (data_version,)).fetchone()
    if row is None:
        return 0
    trees = read(Path(row[0]))
    store(conn, data_version, row[1], trees)
    conn.commit()
    return len(trees)
