"""core/data/quality rules 1-5 and the examples (P1-09)."""
from datetime import date, datetime, timedelta, timezone

import pytest

from city_db import store_test_city
from fixture_data import recorded, test_city as city
from sct.data import districts, population, quality as Q, weather as W
from sct.db.versions import newest_version, record_fetch
from sct.parameters import defaults
from test_districts import NAMES, write

P = defaults()
T = datetime(2026, 12, 7, tzinfo=timezone.utc)


def by_name(checks):
    return {(c.source, c.name): c for c in checks}


# ---- grading (rule 3, rule 4: thresholds are parameters) ------------------

@pytest.mark.parametrize("now, before, want", [(100, 100, "pass"), (97, 100, "warning"), (89, 100, "fail"),
                                               (70, 100, "fail"), (100, None, "pass")])
def test_change_against_previous_version(now, before, want):
    assert Q.grade_change("roads", "length_change", now, before, P["quality_road_length_change"]).result == want


@pytest.mark.parametrize("share, want", [(1.0, "pass"), (0.985, "warning"), (0.94, "fail")])
def test_largest_component_thresholds(share, want):
    assert Q.grade_below("roads", "largest_component", share, P["quality_largest_component_share"]).result == want


@pytest.mark.parametrize("hours, want", [(168, "pass"), (100, "warning"), (23, "fail")])
def test_forecast_hours(hours, want):
    assert Q.weather(hours, P)[0].result == want


def test_rule4_thresholds_are_parameters():
    for name in ("quality_road_length_change", "quality_largest_component_share", "quality_building_count_change",
                 "quality_population_district_diff", "quality_district_count", "quality_forecast_hours",
                 "quality_area_margin", "quality_outside_share"):
        assert name in P


# ---- OSM sources on the test city -----------------------------------------

def test_roads_buildings_stations_pass_on_the_test_city(db):
    v, _ = store_test_city(db, city())
    checks = by_name(Q.roads(db, v, P) + Q.buildings(db, v, P) + Q.stations(db, v, P))
    assert checks[("roads", "geometry")].result == "pass"
    assert checks[("roads", "provenance")].result == "pass"
    assert checks[("roads", "largest_component")].numbers["value"] == 1.0
    assert checks[("roads", "length_change")].result == "pass"          # no previous version
    assert checks[("stations", "unmatched")].result == "pass"


def test_example_30_percent_fewer_roads_fails(db):
    v1, _ = store_test_city(db, city())
    v2, _ = store_test_city(db, city(), on=date(2026, 12, 14))
    ids = [r[0] for r in db.execute("SELECT id FROM data.road_segment WHERE data_version = %s ORDER BY id", (v2,))]
    db.execute("DELETE FROM data.road_segment WHERE data_version = %s AND id = ANY(%s)", (v2, ids[:int(len(ids) * .3)]))
    c = by_name(Q.roads(db, v2, P))[("roads", "length_change")]
    assert c.result == "fail" and c.numbers["change"] > 0.10


def test_largest_component_counts_cut_off_nodes(db):
    v, _ = store_test_city(db, city())
    db.execute("INSERT INTO data.road_node (data_version, id, node_type, geom, fetch_id) "
               "SELECT data_version, 999, 'none', geom, fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,))
    c = by_name(Q.roads(db, v, P))[("roads", "largest_component")]
    assert c.numbers["value"] < 1.0 and c.numbers["nodes"] == 26


def test_geometry_outside_sofia_fails(db):
    v, _ = store_test_city(db, city())
    db.execute("INSERT INTO data.osm_extract (data_version, fetch_id, path, bytes, boundary) SELECT %s, fetch_id, 'x', 0, "
               "ST_Multi(ST_Expand(ST_SetSRID(ST_MakePoint(23.32, 42.65), 4326), 0.03)) FROM data.road_node "
               "WHERE data_version = %s LIMIT 1", (v, v))
    assert by_name(Q.roads(db, v, P))[("roads", "geometry")].result == "pass"
    db.execute("UPDATE data.road_node SET geom = ST_SetSRID(ST_MakePoint(24.5, 42.1), 4326) "
               "WHERE data_version = %s AND id = 1", (v,))
    g = [c for c in Q.roads(db, v, P) if c.name == "geometry" and c.numbers["outside"]]
    assert g and g[0].result == "fail" and g[0].numbers["outside"] == 1


def test_geometry_outside_fails_only_above_the_share(db):
    """Ways crossing the border are kept whole, so a few features past the margin are normal."""
    v, _ = store_test_city(db, city())
    db.execute("INSERT INTO data.osm_extract (data_version, fetch_id, path, bytes, boundary) SELECT %s, fetch_id, 'x', 0, "
               "ST_Multi(ST_Expand(ST_SetSRID(ST_MakePoint(23.32, 42.65), 4326), 0.03)) FROM data.road_node "
               "WHERE data_version = %s LIMIT 1", (v, v))
    db.execute("UPDATE data.road_node SET geom = ST_SetSRID(ST_MakePoint(24.5, 42.1), 4326) "
               "WHERE data_version = %s AND id = 1", (v,))
    nodes = lambda p: by_name([c for c in Q.roads(db, v, p) if c.numbers.get("outside")])[("roads", "geometry")]
    c = nodes(P)                                                    # 1 of 25 nodes: 4% > 1%
    assert c.result == "fail" and c.numbers["outside"] == 1 and c.numbers["outside_share"] == 0.04
    assert nodes({**P, "quality_outside_share": 0.05}).result == "pass"


def test_example_unmatched_fire_stations_warn_by_name(db):
    v, _ = store_test_city(db, city())
    f = db.execute("SELECT fetch_id FROM data.station WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
    for sid in ("a1", "f1"):
        db.execute("INSERT INTO data.station_check (data_version, kind, service, station_id, geom, fetch_id) "
                   "SELECT data_version, 'list_only', service, id, geom, fetch_id FROM data.station "
                   "WHERE data_version = %s AND id = %s", (v, sid))
    c = by_name(Q.stations(db, v, P))[("stations", "unmatched")]
    assert c.result == "warning" and len(c.numbers["unmatched"]) == 2


def test_buildings_count_change(db):
    v1, _ = store_test_city(db, city())
    v2, _ = store_test_city(db, city(), on=date(2026, 12, 14))
    for v, n in ((v1, 100), (v2, 97)):
        f = db.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
        for i in range(n):
            db.execute("INSERT INTO data.building (data_version, id, building_type, footprint_m2, geom, fetch_id) "
                       "VALUES (%s, %s, 'house', 100, ST_SetSRID(ST_MakePoint(23.3, 42.65), 4326), %s)", (v, f"w{i}", f))
    assert by_name(Q.buildings(db, v2, P))[("buildings", "count_change")].result == "warning"


# ---- rules 1-2 in the OSM pipeline: a fail stops the load ------------------

def test_rule2_failed_osm_load_is_dropped_and_last_good_data_stays(db, tmp_path, monkeypatch):
    from sct.sync import osm, pipeline
    good, _ = store_test_city(db, city())
    fake = osm.Extract("2026-12-14", tmp_path / "osm" / "2026-12-14" / "sofia.osm.pbf", 0)

    def fake_sync(conn, d, on, source, ready):
        nonlocal fake
        v, _ = store_test_city(conn, city(), on=on)
        f = conn.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
        conn.execute("DELETE FROM data.road_segment WHERE data_version = %s AND id > 20", (v,))    # broken download
        fake = osm.Extract(v, fake.path, f)
        return fake

    monkeypatch.setattr(pipeline.osm, "sync", fake_sync)
    for m in ("road_network", "buildings", "stations", "candidate_sites"):
        monkeypatch.setattr(getattr(pipeline, m), "load", lambda *a, **k: None)
    monkeypatch.setattr(pipeline.districts, "ensure_loaded", lambda *a: False)
    monkeypatch.setattr(pipeline.population, "ensure_loaded", lambda *a: False)
    with pytest.raises(osm.SyncError, match="quality"):
        pipeline.osm_version(db, date(2026, 12, 14), osm_dir=tmp_path / "osm")
    assert newest_version(db) == good
    st, err = db.execute("SELECT status, error FROM source_fetch WHERE id = %s", (fake.fetch_id,)).fetchone()
    assert st == "failed" and "length_change" in err
    rep = db.execute("SELECT result FROM quality_report WHERE fetch_id = %s AND check_name = 'length_change'",
                     (fake.fetch_id,)).fetchone()
    assert rep == ("fail",)


# ---- once sources ------------------------------------------------------------

def test_districts_load_runs_its_checks(db, tmp_path):
    b, c = write(tmp_path)
    f = districts.load(db, b, c, T)
    rows = db.execute("SELECT check_name, result FROM quality_report WHERE fetch_id = %s ORDER BY 1", (f,)).fetchall()
    assert ("count", "pass") in rows and ("provenance", "pass") in rows


def test_population_totals_must_match_nsi(db, tmp_path):
    from test_population import _write_sources
    b, c = write(tmp_path)
    districts.load(db, b, c, T)
    g, e = _write_sources(tmp_path, [(23.002, 42.700, 30)], [])
    with pytest.raises(Q.QualityError) as err:        # 23 of 24 districts have no points: totals cannot match
        population.load(db, T, g, e)
    assert err.value.checks[0].name == "district_totals"
    assert db.execute("SELECT count(*) FROM data.population_point").fetchone()[0] == 0
    assert db.execute("SELECT status FROM source_fetch WHERE source = 'population'").fetchone()[0] == "failed"


def test_weather_too_short_forecast_keeps_the_stored_one(db):
    full = recorded("open_meteo_forecast")
    now = datetime(2026, 12, 11, tzinfo=timezone.utc)
    W.refresh(db, P, now, get=lambda u: full)
    stored = db.execute("SELECT count(*) FROM data.weather_hour").fetchone()[0]
    short = {**full, "hourly": {k: v[:20] for k, v in full["hourly"].items()}}
    with pytest.raises(Q.QualityError):
        W.refresh(db, P, now + timedelta(hours=1), get=lambda u: short)
    assert db.execute("SELECT count(*) FROM data.weather_hour").fetchone()[0] == stored
    assert db.execute("SELECT result FROM quality_report WHERE source = 'weather' ORDER BY id DESC LIMIT 1").fetchone() == ("fail",)


def test_rule5_reports_of_the_version_in_use(db):
    v, _ = store_test_city(db, city())
    f = db.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
    Q.record(db, f, v, Q.roads(db, v, P))
    r = Q.reports(db, v)
    assert {x["check"] for x in r} >= {"geometry", "provenance", "length_change", "largest_component"}


def test_rule2_a_version_is_used_only_when_loaded_and_a_crash_leaves_none(db, tmp_path, monkeypatch):
    from sct.sync import osm, pipeline
    good, _ = store_test_city(db, city())
    seen = []

    def fake_sync(conn, d, on, source, ready):
        v, _ = store_test_city(conn, city(), on=on)
        conn.execute("UPDATE data_version SET ready = %s WHERE id = %s", (ready, v))
        conn.commit()
        f = conn.execute("SELECT fetch_id FROM data.road_node WHERE data_version = %s LIMIT 1", (v,)).fetchone()[0]
        return osm.Extract(v, tmp_path / "osm" / v / "sofia.osm.pbf", f)

    def broken(conn, *a, **k):
        seen.append(newest_version(conn))
        raise ValueError("bad file")

    monkeypatch.setattr(pipeline.osm, "sync", fake_sync)
    monkeypatch.setattr(pipeline.districts, "ensure_loaded", lambda *a: False)
    monkeypatch.setattr(pipeline.population, "ensure_loaded", lambda *a: False)
    monkeypatch.setattr(pipeline.road_network, "load", broken)
    with pytest.raises(osm.SyncError, match="bad file"):
        pipeline.osm_version(db, date(2026, 12, 14), osm_dir=tmp_path / "osm")
    assert seen == [good] and newest_version(db) == good
    assert db.execute("SELECT count(*) FROM data_version").fetchone() == (1,)
