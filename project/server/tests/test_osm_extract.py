"""P1-01: the extract is cut, stored as a data version with provenance."""
from datetime import date, datetime, timezone

import pytest

from fixture_data import real_sample_boundary, real_sample_pbf
from sct.db.versions import newest_version, tables_missing_provenance
from sct.sync import osm

NOW = datetime(2026, 12, 7, 3, 0, tzinfo=timezone.utc)


def test_sync_stores_a_version_with_provenance(db, tmp_path):
    ex = osm.sync(db, tmp_path, date(2026, 12, 7), source=real_sample_pbf(), boundary=real_sample_boundary(), now=NOW)
    assert ex.data_version == "2026-12-07" == newest_version(db)
    assert ex.path.exists() and ex.path.stat().st_size > 100_000
    source, fetched_at, status = db.execute(
        "SELECT source, fetched_at, status FROM source_fetch WHERE id = %s", (ex.fetch_id,)).fetchone()
    assert (source, fetched_at, status) == ("osm", NOW, "ok")
    valid, area_km2, has_time = db.execute(
        "SELECT ST_IsValid(boundary), ST_Area(boundary::geography) / 1e6, osm_timestamp IS NOT NULL "
        "FROM data.osm_extract WHERE data_version = %s", (ex.data_version,)).fetchone()
    assert valid and 2.5 < area_km2 < 3.0          # Oborishte is 2.7 km²
    assert has_time
    assert tables_missing_provenance(db) == []


def test_cut_keeps_only_what_touches_the_boundary(db, tmp_path):
    ex = osm.sync(db, tmp_path, date(2026, 12, 7), source=real_sample_pbf(), boundary=real_sample_boundary(), now=NOW)
    # the sample was itself cut to this boundary, so re-cutting keeps almost everything
    assert ex.path.stat().st_size > 0.9 * real_sample_pbf().stat().st_size


def test_failed_sync_keeps_the_last_good_version(db, tmp_path):
    osm.sync(db, tmp_path, date(2026, 12, 7), source=real_sample_pbf(), boundary=real_sample_boundary(), now=NOW)
    bad = tmp_path / "broken.osm.pbf"
    bad.write_bytes(b"not a pbf")
    with pytest.raises(osm.SyncError):
        osm.sync(db, tmp_path, date(2026, 12, 14), source=bad, boundary=real_sample_boundary(), now=NOW)
    assert newest_version(db) == "2026-12-07"
    assert db.execute("SELECT status FROM source_fetch ORDER BY id DESC LIMIT 1").fetchone()[0] == "failed"


def test_boundary_is_found_by_relation_id(tmp_path):
    # the sample holds the Oborishte relation (3759437), not the municipality
    b = osm.boundary_file(real_sample_pbf(), 3759437, tmp_path / "b.osm")
    assert osm.boundary_geojson(b)["type"] == "MultiPolygon"
