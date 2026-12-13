"""Stations: the repo list, checked against OSM (core/data/stations)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import osmium
import psycopg
from pyproj import Geod
from shapely import wkb

from sct.db.versions import record_fetch

GEOD = Geod(ellps="WGS84")
LIST_PATH = Path(__file__).resolve().parents[3] / "data" / "stations.json"


@dataclass
class Station:
    id: str
    service: str
    name: str
    address: str | None
    lon: float
    lat: float
    crews_total: int


@dataclass
class OsmStation:
    osm_id: str
    service: str
    name: str
    lon: float
    lat: float


def read_list(path: Path = LIST_PATH, default_crews: int = 2) -> list[Station]:
    """Rules 1-3: the list decides; ids are unique; crews default to 2."""
    rows = json.loads(path.read_text(encoding="utf-8"))["stations"]
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("station ids must be unique")
    return [Station(r["id"], r["service"], r["name"], r.get("address"), r["location"][0], r["location"][1],
                    int(r.get("crews_total", default_crews))) for r in rows]


def service_of(tags: dict) -> str | None:
    if tags.get("amenity") == "fire_station":
        return "fire"
    if "ambulance_station" in (tags.get("emergency"), tags.get("amenity")):
        return "ambulance"
    return None


def read_osm(path: Path) -> list[OsmStation]:
    factory = osmium.geom.WKBFactory()
    out = []
    for o in osmium.FileProcessor(str(path)).with_areas().with_locations():
        tags = dict(o.tags)
        svc = service_of(tags)
        if svc is None:
            continue
        if o.is_node():
            lon, lat, oid = o.location.lon, o.location.lat, f"n{o.id}"
        elif o.is_area():
            c = wkb.loads(factory.create_multipolygon(o), hex=True).centroid
            lon, lat = c.x, c.y
            oid = f"w{o.orig_id()}" if o.from_way() else f"r{o.orig_id()}"
        else:
            continue
        out.append(OsmStation(oid, svc, tags.get("name", ""), lon, lat))
    return out


def distance_m(a_lon, a_lat, b_lon, b_lat) -> float:
    return GEOD.inv(a_lon, a_lat, b_lon, b_lat)[2]


def check(stations: list[Station], osm: list[OsmStation], match_radius: float) -> list[dict]:
    """Rule 4: an OSM station of the same service within `match_radius` is the
    same station. Each OSM station matches at most one list station, nearest first."""
    pairs = sorted(
        (distance_m(s.lon, s.lat, o.lon, o.lat), i, j)
        for i, s in enumerate(stations) for j, o in enumerate(osm) if s.service == o.service)
    used_s, used_o, out = set(), set(), []
    for d, i, j in pairs:
        if d > match_radius or i in used_s or j in used_o:
            continue
        used_s.add(i); used_o.add(j)
        s, o = stations[i], osm[j]
        out.append({"kind": "matched", "service": s.service, "station_id": s.id, "osm_id": o.osm_id,
                    "osm_name": o.name, "distance_m": round(d, 1), "lon": s.lon, "lat": s.lat})
    for i, s in enumerate(stations):
        if i not in used_s:
            out.append({"kind": "list_only", "service": s.service, "station_id": s.id, "osm_id": None,
                        "osm_name": None, "distance_m": None, "lon": s.lon, "lat": s.lat})
    for j, o in enumerate(osm):
        if j not in used_o:
            out.append({"kind": "osm_only", "service": o.service, "station_id": None, "osm_id": o.osm_id,
                        "osm_name": o.name, "distance_m": None, "lon": o.lon, "lat": o.lat})
    return out


def store(conn: psycopg.Connection, data_version: str, list_fetch: int, osm_fetch: int,
          stations: list[Station], diffs: list[dict]) -> None:
    conn.execute("DELETE FROM data.station WHERE data_version = %s", (data_version,))
    conn.execute("DELETE FROM data.station_check WHERE data_version = %s", (data_version,))
    for s in stations:
        conn.execute("INSERT INTO data.station VALUES (%s, %s, %s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)",
                     (data_version, s.id, s.service, s.name, s.address, s.crews_total, s.lon, s.lat, list_fetch))
    for d in diffs:
        conn.execute("INSERT INTO data.station_check VALUES (%s, %s, %s, %s, %s, %s, %s, "
                     "ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)",
                     (data_version, d["kind"], d["service"], d["station_id"], d["osm_id"], d["osm_name"],
                      d["distance_m"], d["lon"], d["lat"], osm_fetch))
    conn.commit()


def load(conn: psycopg.Connection, data_version: str, now: datetime, match_radius: float,
         path: Path = LIST_PATH) -> list[dict]:
    """At every OSM sync: store the list for the version and the check against OSM."""
    pbf, osm_fetch = conn.execute(
        "SELECT path, fetch_id FROM data.osm_extract WHERE data_version = %s", (data_version,)).fetchone()
    from sct.parameters import defaults
    stations = read_list(path, defaults(conn)["crews_total_default"])
    diffs = check(stations, read_osm(Path(pbf)), match_radius)
    list_fetch = record_fetch(conn, "station_list", now, ref=str(path.name))
    store(conn, data_version, list_fetch, osm_fetch, stations, diffs)
    return diffs


def free_crews(stations: list[Station]) -> dict[str, int]:
    """Rule 5: with no changes in a scenario, every crew is free."""
    return {s.id: s.crews_total for s in stations}
