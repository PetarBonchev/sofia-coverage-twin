"""core/data/buildings rules 1-3 and the example."""
from datetime import date, datetime, timezone

import pytest

from fixture_data import real_sample_boundary, real_sample_pbf
from osm_xml import LAT0, LON0, write_osm
from sct.data import buildings
from sct.db.versions import create_version, record_fetch
from sct.sync import osm

T = datetime(2026, 12, 7, tzinfo=timezone.utc)


def square(nid0, x, y, size=20):
    return {nid0: (x, y, {}), nid0 + 1: (x + size, y, {}), nid0 + 2: (x + size, y + size, {}), nid0 + 3: (x, y + size, {})}


def ring(nid0):
    return [nid0, nid0 + 1, nid0 + 2, nid0 + 3, nid0]


def test_example_apartments_polygon_gives_one_point_at_its_centre(tmp_path):
    p = write_osm(tmp_path / "b.osm", square(1, 0, 0), [(10, ring(1), {"building": "apartments", "building:levels": "8"})])
    [b] = buildings.read(p)
    assert (b.id, b.building_type, b.levels) == ("w10", "apartments", 8)
    assert b.lat == pytest.approx(LAT0 + 10 / 111_132, abs=1e-6)
    assert b.lon == pytest.approx(LON0 + 10 / 81_786, abs=1e-6)
    assert b.footprint_m2 == pytest.approx(400, rel=0.02)


def test_rule1_every_building_whatever_its_type(tmp_path):
    nodes = {**square(1, 0, 0), **square(11, 100, 0), **square(21, 200, 0)}
    ways = [(10, ring(1), {"building": "yes"}), (11, ring(11), {"building": "shed"}),
            (12, ring(21), {"building": "no", "amenity": "parking"})]
    got = {b.id: b.building_type for b in buildings.read(write_osm(tmp_path / "b.osm", nodes, ways))}
    assert got == {"w10": "yes", "w11": "shed"}


def test_rule2_district_of_the_centre_and_border_goes_to_smaller_id(db):
    f = record_fetch(db, "osm", T)
    v = create_version(db, f, date(2026, 12, 7))
    dfetch = record_fetch(db, "districts", T)
    for did, x0, x1 in ((2, 23.30, 23.31), (1, 23.31, 23.32)):
        db.execute("INSERT INTO data.district VALUES (%s, %s, 'd', 'd', 0, "
                   "ST_Multi(ST_MakeEnvelope(%s, 42.69, %s, 42.71, 4326)))", (dfetch, did, x0, x1))
    db.execute("INSERT INTO data_version_fetch VALUES (%s, 'districts', %s)", (v, dfetch))
    bs = [buildings.Building("w1", "yes", None, None, 10, 23.305, 42.70),
          buildings.Building("w2", "yes", None, None, 10, 23.31, 42.70),     # on the border of 1 and 2
          buildings.Building("w3", "yes", None, None, 10, 23.40, 42.70)]     # outside
    buildings.store(db, v, f, bs)
    got = dict(db.execute("SELECT id, district FROM data.building").fetchall())
    assert got == {"w1": 2, "w2": 1, "w3": None}


def test_real_sample(db, tmp_path):
    ex = osm.sync(db, tmp_path, date(2026, 12, 7), source=real_sample_pbf(), boundary=real_sample_boundary(), now=T)
    n = buildings.load(db, ex.data_version)
    assert n > 1000
    small, typed = db.execute("SELECT count(*) FILTER (WHERE footprint_m2 < 1), count(DISTINCT building_type) "
                              "FROM data.building").fetchone()
    assert small == 0 and typed > 5
