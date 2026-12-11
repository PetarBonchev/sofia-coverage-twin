"""data-sync/data rules 1-7 and the example (P7-01)."""
from datetime import date, datetime, timedelta, timezone

import pytest
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from starlette.testclient import TestClient

from sct import data_status, jobs
from sct.api.app import app
from sct.db.versions import create_version, newest_version, prune_versions, record_fetch
from sct.sync import osm
from sct.sync import pipeline
from sct.sync.__main__ import SOFIA, schedule
from sct.sync.reload import reload

T = datetime(2026, 12, 7, 3, tzinfo=timezone.utc)


def _version(db, on: date) -> str:
    v = create_version(db, record_fetch(db, "osm", datetime.combine(on, datetime.min.time(), timezone.utc)), on)
    db.commit()
    return v


def test_schedule_follows_the_source_table():
    s = BackgroundScheduler(timezone=SOFIA)
    now = datetime(2026, 12, 9, 12, tzinfo=SOFIA)
    schedule(s, first_install=True, now=now)
    jobs_ = {j.id: j for j in s.get_jobs()}
    osm_t = jobs_["osm"].trigger
    assert isinstance(osm_t, CronTrigger)
    nxt = osm_t.get_next_fire_time(None, now)
    assert (nxt.weekday(), nxt.hour, nxt.minute) == (0, 3, 0)                 # weekly, Monday 03:00
    assert osm_t.get_next_fire_time(None, nxt + timedelta(minutes=1)) - nxt == timedelta(days=7)
    w = jobs_["weather"].trigger
    assert isinstance(w, IntervalTrigger) and w.interval == timedelta(hours=6)   # every 6 h
    assert "osm_install" in jobs_                                              # rule 1: at install
    s2 = BackgroundScheduler(timezone=SOFIA)
    schedule(s2, first_install=False, now=now)
    assert "osm_install" not in {j.id for j in s2.get_jobs()}


def test_rule1_once_sources_reload_only_by_hand(db):
    from sct.data import districts
    a = reload(db, "districts", T)
    assert not districts.ensure_loaded(db, T)            # loading at install does not load again
    b = reload(db, "districts", T + timedelta(days=1))
    assert b > a
    with pytest.raises(ValueError):
        reload(db, "osm", T)


def test_rule2_each_osm_sync_is_a_version_holding_all_newest_fetches(db):
    record_fetch(db, "open_meteo", T)
    v = _version(db, date(2026, 12, 7))
    sources = {r[0] for r in db.execute("SELECT source FROM data_version_fetch WHERE data_version = %s", (v,))}
    assert sources == {"osm", "open_meteo"}


def test_rules3_4_keep_weeks_and_versions_of_saved_scenarios(db):
    vs = [_version(db, date(2026, 10, 5) + timedelta(weeks=i)) for i in range(10)]
    db.execute("INSERT INTO scenario (id, data_version, saved, body) VALUES ('s1', %s, true, '{}')", (vs[0],))
    gone = prune_versions(db, 8)
    db.commit()
    left = [r[0] for r in db.execute("SELECT id FROM data_version ORDER BY id")]
    assert gone == [vs[1]]
    assert left == [vs[0]] + vs[2:]


def test_rule5_a_gone_version_is_downloaded_again(db):
    calls = []

    def restore(conn, on):
        calls.append(on)
        return _version(conn, on)

    _version(db, date(2026, 12, 7))
    used, notice = pipeline.resolve(db, "2026-10-05", restore)
    assert (used, notice, calls) == ("2026-10-05", None, [date(2026, 10, 5)])
    assert pipeline.resolve(db, "2026-10-05", restore) == ("2026-10-05", None)    # now there
    assert len(calls) == 1
    assert pipeline.dated_url(date(2026, 10, 5)).endswith("/europe/bulgaria/bulgaria-261005.osm.pbf")


def test_rule5_if_that_fails_the_newest_is_used_and_the_user_is_told(db):
    _version(db, date(2026, 12, 7))

    def fail(conn, on):
        raise osm.SyncError("404")

    used, notice = pipeline.resolve(db, "2026-01-05", fail)
    assert used == "2026-12-07"
    assert notice == {"code": "data_version_gone", "message_key": "notice.data_version_gone",
                      "params": {"wanted": "2026-01-05", "used": "2026-12-07"}}


def test_rule5_through_a_job(db, monkeypatch):
    _version(db, date(2026, 12, 7))
    monkeypatch.setattr(pipeline, "osm_version", lambda conn, on, src: (_ for _ in ()).throw(osm.SyncError("gone")))
    c = TestClient(app)
    r = c.post("/api/v1/processes/sleep/execution", json={"inputs": {"steps": 1, "delay_s": 0, "data_version": "2026-01-05"}})
    assert r.status_code == 201
    from sct import processes
    monkeypatch.setattr(processes.REGISTRY["sleep"], "needs_data", True)
    jobs.run_next(db)
    res = c.get(f"/api/v1/jobs/{r.json()['job_id']}/results").json()
    assert res["data_version"] == "2026-12-07"
    assert res["notice"]["code"] == "data_version_gone"


def test_rule6_and_example_failed_sync_keeps_data_and_shows_age(db, tmp_path):
    v = _version(db, date(2026, 12, 2))
    bad = tmp_path / "missing.osm.pbf"
    with pytest.raises(osm.SyncError):
        pipeline.osm_version(db, date(2026, 12, 9), bad, osm_dir=tmp_path / "osm",
                             now=datetime(2026, 12, 9, 3, tzinfo=timezone.utc))
    assert newest_version(db) == v                                     # last good data stays
    st = {g["group"]: g for g in data_status.status(db, now=datetime(2026, 12, 11, tzinfo=timezone.utc))}
    roads = st["roads"]
    assert roads["age_s"] == 9 * 86400 and roads["stale"] is True      # "road data is 9 days old"
    assert roads["last_failure"] is not None
    assert st["population"]["interval_s"] is None and st["population"]["stale"] is False   # once


def test_rule6_fresh_data_is_not_stale(db):
    record_fetch(db, "open_meteo", datetime(2026, 12, 11, 1, tzinfo=timezone.utc))
    st = {g["group"]: g for g in data_status.status(db, now=datetime(2026, 12, 11, 3, tzinfo=timezone.utc))}
    assert st["weather"]["age_s"] == 7200 and st["weather"]["stale"] is False
    assert st["roads"]["fetched_at"] is None and st["roads"]["stale"] is True


def test_rule7_every_data_table_records_its_fetch(db):
    from sct.db.versions import tables_missing_provenance
    assert tables_missing_provenance(db) == []


def test_data_status_endpoint(db):
    r = TestClient(app).get("/api/v1/data-status")
    assert r.status_code == 200
    assert [g["group"] for g in r.json()["groups"]] == ["roads", "weather", "population", "districts"]


def test_rule6_failed_weather_sync_is_recorded(db, db_url, monkeypatch):
    from sct.data import weather
    from sct.sync import __main__ as sync_main

    def boom(*a, **k):
        raise OSError("offline")

    monkeypatch.setattr(weather, "refresh", boom)
    monkeypatch.setattr(sync_main, "database_url", lambda: db_url)
    sync_main.weather_sync()
    row = db.execute("SELECT status, error FROM source_fetch WHERE source = 'open_meteo'").fetchone()
    assert row == ("failed", "offline")
