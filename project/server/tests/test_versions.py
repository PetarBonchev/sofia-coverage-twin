"""data-sync/data rules 2-4 and 7."""
from datetime import date, datetime, timedelta, timezone

import psycopg
import pytest

from sct.db.migrate import migrate
from sct.db.versions import (create_version, newest_version, prune_versions, record_fetch,
                             tables_missing_provenance)

T0 = datetime(2026, 10, 5, 3, 0, tzinfo=timezone.utc)


def weekly(db, n, start=T0):
    ids = []
    for i in range(n):
        at = start + timedelta(weeks=i)
        f = record_fetch(db, "osm", at, ref="geofabrik/bulgaria-latest.osm.pbf")
        ids.append(create_version(db, f, at.date()))
    return ids


def test_migrations_run_once(db):
    assert migrate(db) == []


def test_rule2_each_osm_sync_makes_a_version_with_all_current_data(db):
    census = record_fetch(db, "nsi_census", T0 - timedelta(days=30))
    w_old = record_fetch(db, "open_meteo", T0 - timedelta(hours=12))
    w_new = record_fetch(db, "open_meteo", T0 - timedelta(hours=6))
    record_fetch(db, "open_meteo", T0 - timedelta(hours=1), status="failed", error="timeout")
    osm = record_fetch(db, "osm", T0)
    v = create_version(db, osm, date(2026, 12, 7))
    assert v == "2026-12-07"
    members = dict(db.execute("SELECT source, fetch_id FROM data_version_fetch WHERE data_version = %s", (v,)).fetchall())
    # the newest good fetch of each source; the failed weather fetch is skipped
    assert members == {"osm": osm, "nsi_census": census, "open_meteo": w_new}
    assert w_old not in members.values()
    assert newest_version(db) == v


def test_rule2_failed_sync_makes_no_version(db):
    f = record_fetch(db, "osm", T0, status="failed", error="download failed")
    with pytest.raises(ValueError):
        create_version(db, f, T0.date())


def test_rule3_keeps_the_last_8_weekly_versions(db):
    ids = weekly(db, 10)
    assert prune_versions(db, 8) == ids[:2]
    assert [r[0] for r in db.execute("SELECT id FROM data_version ORDER BY id")] == ids[2:]


def test_rule4_version_of_a_saved_scenario_is_kept(db):
    ids = weekly(db, 10)
    db.execute("INSERT INTO scenario (id, data_version, saved) VALUES ('s1', %s, true)", (ids[0],))
    db.execute("INSERT INTO scenario (id, data_version, saved) VALUES ('s2', %s, false)", (ids[1],))
    db.execute("DELETE FROM scenario WHERE id = 's2'")  # unsaved scenarios do not hold a version
    assert prune_versions(db, 8) == [ids[1]]
    assert db.execute("SELECT count(*) FROM data_version").fetchone()[0] == 9


def test_rule7_fetch_needs_source_and_time(db):
    with pytest.raises(ValueError):
        record_fetch(db, "osm", datetime(2026, 12, 7))  # no time zone
    with pytest.raises(psycopg.errors.NotNullViolation):
        db.execute("INSERT INTO source_fetch (source) VALUES ('osm')")


def test_rule7_data_tables_must_carry_fetch_id(db):
    db.execute("CREATE TABLE data.good (id int, fetch_id bigint NOT NULL REFERENCES source_fetch(id))")
    db.execute("CREATE TABLE data.bad (id int, fetch_id bigint)")
    assert tables_missing_provenance(db) == ["bad"]
