"""Ambulance receiving sites. The curated list owns coordinates and transport counts."""

import json
from datetime import datetime, UTC
import osmium
from shapely import wkb
from psycopg.types.json import Jsonb
from sct.data import stations as st
from sct.db.versions import newest_version, record_fetch


def read_list():
    raw = json.loads(st.LIST_PATH.with_name("hospitals.json").read_text())
    return [
        {**h, "source": raw["source"], "share": h["transports"] / 37178 if h["transports"] else None}
        for h in raw["hospitals"]
    ]


def load(conn, version, radius):
    path = conn.execute("SELECT path FROM data.osm_extract WHERE data_version=%s", (version,)).fetchone()[0]
    osm = []
    factory = osmium.geom.WKBFactory()
    for o in osmium.FileProcessor(path).with_areas().with_locations():
        if o.tags.get("amenity") != "hospital" and o.tags.get("healthcare") != "hospital":
            continue
        if o.is_node():
            x, y, key = o.location.lon, o.location.lat, f"n{o.id}"
        elif o.is_area():
            centroid = wkb.loads(factory.create_multipolygon(o), hex=True).centroid
            x, y, key = centroid.x, centroid.y, ("w" if o.from_way() else "r") + str(o.orig_id())
        else:
            continue
        osm.append(st.OsmStation(key, "hospital", o.tags.get("name", ""), x, y))
    store(conn, version, read_list(), osm, radius)


def store(conn, v, rows, osm, radius):
    sites = [st.Station(h["id"], "hospital", h["name"], None, *h["location"], 0) for h in rows]
    checks = st.check(sites, osm, radius)
    list_fetch = record_fetch(conn, "hospital_list", datetime.now(UTC), ref="hospitals.json")
    osm_fetch = conn.execute(
        "SELECT fetch_id FROM data_version_fetch WHERE data_version=%s AND source = 'osm'", (v,)
    ).fetchone()[0]
    with conn.cursor() as c:
        c.execute("DELETE FROM data.hospital WHERE data_version=%s", (v,))
        c.execute("DELETE FROM data.hospital_check WHERE data_version=%s", (v,))
        c.executemany(
            "INSERT INTO data.hospital VALUES (%s,%s,%s,%s,%s,%s,%s,ST_SetSRID(ST_Point(%s,%s),4326),%s)",
            [
                (
                    v,
                    h["id"],
                    h["name"],
                    h["emergency"],
                    h["transports"],
                    h["share"],
                    h["source"],
                    *h["location"],
                    list_fetch,
                )
                for h in rows
            ],
        )
        c.executemany(
            "INSERT INTO data.hospital_check VALUES (%s,%s,%s)", [(v, Jsonb(d), osm_fetch) for d in checks]
        )
    conn.commit()


def sites(conn, v):
    return [
        dict(id=i, name=n, emergency=e, transports=c, share=s, source=url, location=[x, y])
        for i, n, e, c, s, url, x, y in conn.execute(
            "SELECT id,name,emergency,transports,share,source,ST_X(geom),ST_Y(geom) "
            "FROM data.hospital WHERE data_version=%s ORDER BY id",
            (v,),
        )
    ]


def collection(conn):
    v = newest_version(conn)
    return dict(
        data_version=v,
        hospitals=sites(conn, v),
        differences=[
            d
            for (d,) in conn.execute(
                "SELECT detail FROM data.hospital_check WHERE data_version=%s AND detail->>'kind'<>'matched'",
                (v,),
            )
        ],
    )


def refresh(db, missing_only=False):
    """Upgrade existing imports in place without repeating the road or population import."""
    from sct.parameters import defaults

    versions = db.execute(
        "SELECT o.data_version FROM data.osm_extract o JOIN data_version v ON v.id = o.data_version AND v.ready "
        "ORDER BY o.data_version DESC").fetchall()
    radius = defaults(db)["match_radius"]
    for (v,) in versions:
        if missing_only and sites(db, v):
            continue
        st.load(db, v, datetime.now(UTC), radius)
        load(db, v, radius)
        db.execute("DELETE FROM result_cache WHERE data_version=%s", (v,))
        db.commit()
        print(v, len(sites(db, v)), "receiving sites")


if __name__ == "__main__":
    import argparse
    import psycopg
    from sct.settings import database_url

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--missing", action="store_true", help="Only upgrade versions without hospital records"
    )
    with psycopg.connect(database_url()) as db:
        refresh(db, parser.parse_args().missing)
