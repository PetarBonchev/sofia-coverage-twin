"""future-district/data rule 8: a preset needs open ground."""
from datetime import date, datetime, timezone

import pytest
from starlette.testclient import TestClient

from sct.api.app import app
from sct.db.versions import create_version, record_fetch

# a 100 m square around (23.3, 42.7): about 10 000 m²
D_LON, D_LAT = 50 / (111_320 * 0.7346), 50 / 111_320
RING = [[23.3 - D_LON, 42.7 + D_LAT], [23.3 + D_LON, 42.7 + D_LAT], [23.3 + D_LON, 42.7 - D_LAT],
        [23.3 - D_LON, 42.7 - D_LAT], [23.3 - D_LON, 42.7 + D_LAT]]


@pytest.fixture
def town(db_url, db):
    f = record_fetch(db, "osm", datetime(2026, 12, 1, tzinfo=timezone.utc))
    v = create_version(db, f, date(2026, 12, 1))
    def build(i, m2, lon=23.3, lat=42.7):
        db.execute("INSERT INTO data.building (data_version, id, building_type, footprint_m2, geom, fetch_id) "
                   "VALUES (%s, %s, 'apartments', %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s)", (v, f"w{i}", m2, lon, lat, f))
        db.commit()
    return TestClient(app), build


def test_open_ground_has_room(town):
    client, build = town
    build(1, 400, lon=23.31)                                    # outside the square: not counted
    r = client.post("/api/v1/district-space", json={"ring": RING}).json()
    assert r == {"built_share": 0.0, "limit": 0.05, "free": True}


def test_built_up_ground_is_refused(town):
    client, build = town
    build(1, 600)
    build(2, 900, lon=23.3002)            # 1 500 m² of 10 000
    r = client.post("/api/v1/district-space", json={"ring": RING}).json()
    assert r["built_share"] == pytest.approx(0.15, abs=0.01)
    assert r["free"] is False


def test_a_bad_ring_is_an_error(town):
    client, _ = town
    r = client.post("/api/v1/district-space", json={"ring": [[23.3, 42.7]]})
    assert r.status_code == 400 and r.json()["code"] == "invalid_ring"
