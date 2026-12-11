"""candidate-sites/data rules 1-5 and the example."""
from datetime import date, datetime, timezone

import pytest

from osm_xml import write_osm
from sct.data import buildings, candidate_sites as cs, road_network as rn, stations as st
from sct.db.versions import create_version, record_fetch
from sct.parameters import defaults

T = datetime(2026, 12, 7, tzinfo=timezone.utc)
P = defaults()
MIN = {"ambulance": P["min_area_ambulance"], "fire": P["min_area_fire"]}


def rect(nid0, x, y, w, h, tags):
    nodes = {nid0: (x, y, {}), nid0 + 1: (x + w, y, {}), nid0 + 2: (x + w, y + h, {}), nid0 + 3: (x, y + h, {})}
    return nodes, (nid0, [nid0, nid0 + 1, nid0 + 2, nid0 + 3, nid0], tags)


@pytest.fixture
def town(db, tmp_path):
    nodes = {1: (0, 0, {}), 2: (1000, 0, {}), 3: (0, 500, {}), 4: (1000, 500, {}),
             5: (0, 1000, {}), 6: (1000, 1000, {}), 7: (0, -500, {"amenity": "hospital"})}
    ways = [(1, [1, 2], {"highway": "primary"}),          # 1000 m main road
            (2, [3, 4], {"highway": "residential"}),      # not a main road
            (3, [5, 6], {"highway": "tertiary"})]         # main road crossing a park
    extra = [
        rect(100, 400, 900, 300, 200, {"leisure": "park"}),
        rect(110, 100, 100, 50, 30, {"amenity": "parking"}),                          # 1,500 m² surface
        rect(120, 300, 100, 50, 60, {"amenity": "parking", "parking": "multi-storey"}),
        rect(130, 500, 100, 50, 50, {"landuse": "brownfield"}),                       # 2,500 m²
        rect(140, 700, 100, 50, 50, {"building": "warehouse", "building:levels": "1"}),
        rect(150, 800, 100, 50, 50, {"building": "warehouse", "building:levels": "5"}),
        rect(160, 600, 300, 10, 10, {"building": "garage"}),                          # 100 m²
    ]
    for ns, w in extra:
        nodes.update(ns)
        ways.append(w)
    path = write_osm(tmp_path / "t.osm", nodes, ways)
    f = record_fetch(db, "osm", T)
    v = create_version(db, f, date(2026, 12, 7))
    rn.store(db, v, f, rn.build(path))
    buildings.store(db, v, f, buildings.read(path))
    lf = record_fetch(db, "station_list", T)
    st.store(db, v, lf, f, [st.Station("f1", "fire", "F1", None, 23.31, 42.70, 2)], [])
    cs.store(db, v, f, cs.read_osm(path), P["ideal_spacing"], P["ideal_road_types"])
    return db, v


def test_rule1_ideal_points_every_300m_on_main_roads_only(town):
    db, v = town
    pts = db.execute("SELECT ST_Y(geom) FROM data.ideal_point WHERE data_version = %s", (v,)).fetchall()
    lat0 = 42.70
    on_primary = [p for (p,) in pts if abs(p - lat0) < 1e-6]
    assert len(on_primary) == 4                           # 0, 300, 600, 900 m
    assert not [p for (p,) in pts if abs(p - (lat0 + 500 / 111_132)) < 1e-6]   # residential: none


def test_rule2_no_ideal_point_in_a_park(town):
    db, v = town
    on_tertiary = db.execute(
        "SELECT count(*) FROM data.ideal_point WHERE data_version = %s AND ST_Y(geom) > 42.708", (v,)).fetchone()[0]
    assert on_tertiary == 3                               # 0, 300, 900 m; 600 m lies in the park


def test_example_1500m2_surface_parking_is_for_ambulance_not_fire(town):
    db, v = town
    amb = {s["kind"] for s in cs.spots_for(db, v, "ambulance", MIN) if s["kind"] == "parking"}
    fire = {s["kind"] for s in cs.spots_for(db, v, "fire", MIN) if s["kind"] == "parking"}
    assert amb == {"parking"} and fire == set()


def test_rule3_kinds(town):
    db, v = town
    kinds = {}
    for s in cs.spots_for(db, v, "ambulance", {"ambulance": 0, "fire": 0}):
        kinds.setdefault(s["kind"], []).append(s)
    assert len(kinds["parking"]) == 1                     # multi-storey left out
    assert len(kinds["free_land"]) == 1
    assert len(kinds["building"]) == 2                    # warehouse L1 and the garage; not the L5 warehouse
    assert len(kinds["station"]) == 1 and len(kinds["hospital"]) == 1


def test_rule4_minimum_area_except_station_hospital_user(town):
    db, v = town
    db.execute("INSERT INTO spot_edit (action, area_m2, geom) VALUES ('add', 10, ST_SetSRID(ST_MakePoint(23.3, 42.7), 4326))")
    fire = {s["kind"] for s in cs.spots_for(db, v, "fire", MIN)}
    # the 1,500 m² parking and the 100 m² garage are too small for fire; the 2,500 m² warehouse is not
    assert fire == {"free_land", "building", "station", "hospital", "user"}
    assert [s["area_m2"] for s in cs.spots_for(db, v, "fire", MIN) if s["kind"] == "building"] == [pytest.approx(2500, rel=0.02)]
    amb = {s["kind"] for s in cs.spots_for(db, v, "ambulance", MIN)}
    assert amb == {"parking", "free_land", "building", "station", "hospital", "user"}


def test_rule5_removed_spots_are_excluded(town):
    db, v = town
    sid = next(s["id"] for s in cs.spots_for(db, v, "ambulance", MIN) if s["kind"] == "hospital")
    db.execute("INSERT INTO spot_edit (action, spot_id) VALUES ('remove', %s)", (sid,))
    assert "hospital" not in {s["kind"] for s in cs.spots_for(db, v, "ambulance", MIN)}
