"""core/data/stations rules 1-5 and the examples."""
import json
from datetime import date, datetime, timezone

import pytest

from fixture_data import real_sample_boundary, real_sample_pbf
from osm_xml import LAT0, LON0, write_osm
from sct.data import stations as st
from sct.sync import osm

T = datetime(2026, 12, 7, tzinfo=timezone.utc)


def S(id_, service, lon, lat, crews=2):
    return st.Station(id_, service, id_, None, lon, lat, crews)


def O(oid, service, lon, lat):
    return st.OsmStation(oid, service, oid, lon, lat)


def east(m):          # metres east of LON0 at LAT0
    return LON0 + m / 81_786


def test_example_osm_station_120m_away_is_the_same():
    diffs = st.check([S("a7", "ambulance", LON0, LAT0)], [O("n1", "ambulance", east(120), LAT0)], 300)
    assert [(d["kind"], d["station_id"], d["osm_id"]) for d in diffs] == [("matched", "a7", "n1")]
    assert diffs[0]["distance_m"] == pytest.approx(120, abs=1)


def test_example_new_osm_fire_station_is_reported_and_nothing_changes():
    lst = [S("f1", "fire", LON0, LAT0)]
    diffs = st.check(lst, [O("n1", "fire", LON0, LAT0), O("n2", "fire", east(5000), LAT0)], 300)
    assert {(d["kind"], d["osm_id"]) for d in diffs} == {("matched", "n1"), ("osm_only", "n2")}
    assert lst == [S("f1", "fire", LON0, LAT0)]


def test_rule4_service_must_match_and_radius_counts():
    diffs = st.check([S("a1", "ambulance", LON0, LAT0), S("f1", "fire", LON0, LAT0)],
                     [O("n1", "fire", east(10), LAT0), O("n2", "ambulance", east(301), LAT0)], 300)
    kinds = {(d["kind"], d["station_id"] or d["osm_id"]) for d in diffs}
    assert kinds == {("matched", "f1"), ("list_only", "a1"), ("osm_only", "n2")}


def test_rule4_one_osm_station_matches_one_list_station():
    diffs = st.check([S("f1", "fire", LON0, LAT0), S("f2", "fire", east(50), LAT0)],
                     [O("n1", "fire", east(40), LAT0)], 300)
    assert {(d["kind"], d["station_id"]) for d in diffs} == {("matched", "f2"), ("list_only", "f1")}


def test_rules1_2_3_the_repo_list(tmp_path):
    lst = st.read_list()
    fire = [s for s in lst if s.service == "fire"]
    assert sorted(s.name for s in fire) == [f"0{i} РСПБЗН" for i in range(1, 10)] + [
        "УПБЗН Кремиковци", "УСПБЗН Нови Искър"]   # research §9, Q4
    assert any(s.service == "ambulance" and "Сточна гара" in s.name for s in lst)
    assert all(s.crews_total == 2 for s in lst)
    p = tmp_path / "l.json"
    p.write_text(json.dumps({"stations": [{"id": "x", "service": "fire", "name": "a", "location": [0, 0]},
                                          {"id": "x", "service": "fire", "name": "b", "location": [1, 1]}]}))
    with pytest.raises(ValueError):
        st.read_list(p)


def test_rule5_no_changes_every_crew_free():
    assert st.free_crews([S("a1", "ambulance", 0, 0, 3), S("f1", "fire", 0, 0)]) == {"a1": 3, "f1": 2}


def test_osm_tags_read(tmp_path):
    p = write_osm(tmp_path / "s.osm", {1: (0, 0, {"amenity": "fire_station", "name": "X"}),
                                       2: (10, 0, {"emergency": "ambulance_station"}),
                                       3: (20, 0, {"amenity": "police"})}, [])
    assert {(o.osm_id, o.service) for o in st.read_osm(p)} == {("n1", "fire"), ("n2", "ambulance")}


def test_load_stores_list_and_check(db, tmp_path):
    ex = osm.sync(db, tmp_path, date(2026, 12, 7), source=real_sample_pbf(), boundary=real_sample_boundary(), now=T)
    diffs = st.load(db, ex.data_version, T, 300)
    n = db.execute("SELECT count(*) FROM data.station WHERE data_version = %s", (ex.data_version,)).fetchone()[0]
    assert n == len(st.read_list())
    # Oborishte holds fire unit 01 and the Сточна гара ambulance base
    matched = {d["station_id"] for d in diffs if d["kind"] == "matched"}
    assert {"f01", "a01"} <= matched
