"""P4-01: OGC API Features collections (core/api/conventions) and vector tiles (core/stack rule 5)."""
from datetime import date

import pytest
from starlette.testclient import TestClient

from city_db import store_test_city
from fixture_data import test_city as city
from sct.api.app import app
from sct.api.features import COLLECTIONS


@pytest.fixture
def town(db_url, db):
    v, seg_ids = store_test_city(db, city())
    return TestClient(app), db, v


def test_every_collection_is_listed(town):
    client, _, _ = town
    r = client.get("/api/v1/collections", params={"f": "json"})
    assert r.status_code == 200
    ids = {c["id"] for c in r.json()["collections"]}
    assert set(COLLECTIONS) <= ids


@pytest.mark.parametrize("name", sorted(COLLECTIONS))
def test_every_collection_answers_geojson(town, name):
    client, _, _ = town
    r = client.get(f"/api/v1/collections/{name}/items", params={"f": "json", "limit": 5})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith(("application/geo+json", "application/json"))
    body = r.json()
    assert body["type"] == "FeatureCollection" and isinstance(body["features"], list)


def test_streets_of_the_newest_version_by_default_and_by_choice(town):
    client, db, v = town
    v2, _ = store_test_city(db, city(), on=date(2026, 12, 14))
    body = client.get("/api/v1/collections/streets/items", params={"f": "json", "limit": 1000}).json()
    assert body["numberMatched"] == 80 and {f["properties"]["data_version"] for f in body["features"]} == {v2}
    f = body["features"][0]
    assert f["geometry"]["type"] == "LineString" and {"road_type", "length_m", "speed_limit_kmh"} <= set(f["properties"])
    old = client.get("/api/v1/collections/streets/items", params={"f": "json", "data_version": v}).json()
    assert {x["properties"]["data_version"] for x in old["features"]} == {v}


def test_stations_have_crews_and_settings_override_the_list(town):
    client, db, _ = town
    db.execute("INSERT INTO station_crews (station_id, crews_total) VALUES ('a1', 5)")
    db.commit()
    feats = client.get("/api/v1/collections/stations/items", params={"f": "json"}).json()["features"]
    a1 = next(f for f in feats if f["id"] == "a1")
    assert a1["properties"]["crews_total"] == 5 and a1["properties"]["crews_free"] == 5
    assert a1["properties"]["crews_list"] == 2 and a1["geometry"]["type"] == "Point"


def test_single_item_and_unknown_item(town):
    client, _, v = town
    r = client.get("/api/v1/collections/stations/items/f1", params={"f": "json"})
    assert r.status_code == 200 and r.json()["id"] == "f1"
    assert client.get(f"/api/v1/collections/stations/items/{v}/f1", params={"f": "json"}).json()["id"] == "f1"
    r = client.get("/api/v1/collections/stations/items/nope", params={"f": "json"})
    assert r.status_code == 404 and set(r.json()) == {"code", "message_key", "params"}       # rule 6


def test_bbox_filters(town):
    client, _, _ = town
    feats = client.get("/api/v1/collections/streets/items",
                       params={"f": "json", "bbox": "23.3170,42.6420,23.3185,42.6440", "limit": 1000}).json()
    assert 0 < feats["numberMatched"] < 80


def test_tiles_for_streets_and_buildings(town):
    _, db, v = town
    f = db.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
    db.execute("INSERT INTO data.building (data_version, id, building_type, footprint_m2, geom, fetch_id) "
               "VALUES (%s, 'w1', 'apartments', 500, ST_SetSRID(ST_MakePoint(23.3188, 42.6430), 4326), %s)", (v, f))
    # the zoom-14 tile around the test town
    z, x, y = db.execute("SELECT 14, floor((23.32 + 180) / 360 * 16384)::int, "
                         "floor((1 - ln(tan(radians(42.64)) + 1 / cos(radians(42.64))) / pi()) / 2 * 16384)::int").fetchone()
    s = db.execute("SELECT public.streets(%s, %s, %s, '{}'::json)", (z, x, y)).fetchone()[0]
    b = db.execute("SELECT public.buildings(%s, %s, %s, '{}'::json)", (z, x, y)).fetchone()[0]
    assert s and b"streets" in bytes(s) and b"road_type" in bytes(s)
    assert b and b"buildings" in bytes(b) and b"apartments" in bytes(b)
    other = db.execute("SELECT public.streets(%s, %s, %s, '{\"data_version\": \"1999-01-01\"}'::json)", (z, x, y)).fetchone()[0]
    assert not other                                             # a version with no streets: an empty tile


def test_far_street_tiles_leave_out_the_end_nodes(town):
    """core/view/map: at zoom 12 and below the end nodes (only for picking up close) are not written."""
    _, db, v = town
    def tile(z):
        x, y = db.execute("SELECT floor((23.318 + 180) / 360 * 2 ^ %s)::int, "
                          "floor((1 - ln(tan(radians(42.643)) + 1 / cos(radians(42.643))) / pi()) / 2 * 2 ^ %s)::int", (z, z)).fetchone()
        return bytes(db.execute("SELECT public.streets(%s, %s, %s, '{}'::json)", (z, x, y)).fetchone()[0])
    near, far = tile(14), tile(12)
    assert b"from_node" in near and b"road_type" in near
    assert far and b"road_type" in far and b"from_node" not in far


def test_far_street_tiles_leave_out_service_roads(town):
    """core/view/map: below zoom 13 service roads are not in the street tiles; from 13 they are."""
    _, db, v = town
    db.execute("UPDATE data.road_segment SET road_type = 'service' WHERE data_version = %s", (v,))
    def tile(z):
        x, y = db.execute("SELECT floor((23.318 + 180) / 360 * 2 ^ %s)::int, "
                          "floor((1 - ln(tan(radians(42.643)) + 1 / cos(radians(42.643))) / pi()) / 2 * 2 ^ %s)::int", (z, z)).fetchone()
        return db.execute("SELECT public.streets(%s, %s, %s, '{}'::json)", (z, x, y)).fetchone()[0]
    assert b"service" in bytes(tile(13))
    assert not tile(12)                                           # only service roads here: an empty tile
