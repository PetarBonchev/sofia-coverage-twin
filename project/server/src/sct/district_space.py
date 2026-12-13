"""Room for a future district (future-district/data rule 8): the share of the square already built up.

A preset needs open ground. The real buildings whose points fall in the square are summed by footprint;
above BUILT_LIMIT of the square the place is refused.
"""
from __future__ import annotations

import json

import psycopg

from sct.db.versions import newest_version
from sct.errors import ApiError

BUILT_LIMIT = 0.05   # starting value: centre 30-40 %, estates and house quarters 10-18 %, fields under 1 %


def built_share(conn: psycopg.Connection, ring: list) -> dict:
    """`ring`: the square as a closed ring of [lon, lat]. Returns its built share and whether it has room."""
    if (not isinstance(ring, list) or len(ring) < 4 or ring[0] != ring[-1]
            or not all(isinstance(p, list) and len(p) == 2 and all(isinstance(c, (int, float)) for c in p) for p in ring)):
        raise ApiError(400, "invalid_ring", {"field": "ring"})
    v = newest_version(conn)
    shape = json.dumps({"type": "Polygon", "coordinates": [ring]})
    area, built = conn.execute(
        "WITH sq AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326) AS g) "
        "SELECT ST_Area(sq.g::geography), coalesce((SELECT sum(b.footprint_m2) FROM data.building b "
        "  WHERE b.data_version = %s AND ST_Intersects(b.geom, sq.g)), 0) FROM sq", (shape, v)).fetchone()
    share = float(built) / float(area) if area else 0.0
    return {"built_share": round(share, 4), "limit": BUILT_LIMIT, "free": share <= BUILT_LIMIT}
