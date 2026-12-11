"""Sync service: runs the source refreshes on their schedule (data-sync/data)."""
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg
from apscheduler.schedulers.blocking import BlockingScheduler

from sct.db.versions import newest_version, prune_versions
from sct.heartbeat import beat
from sct.parameters import defaults
from sct.settings import data_dir, database_url
from sct.data import buildings, candidate_sites, districts, population, road_network, stations, weather
from sct.sync import osm

SOFIA = ZoneInfo("Europe/Sofia")
log = logging.getLogger("sct.sync")


def osm_sync() -> None:
    with psycopg.connect(database_url()) as conn:
        try:
            if districts.ensure_loaded(conn, datetime.now(SOFIA)):
                log.info("districts loaded")
            if population.ensure_loaded(conn, datetime.now(SOFIA)):
                log.info("population points loaded")
            ex = osm.sync(conn, data_dir() / "osm", datetime.now(SOFIA).date())
            log.info("osm sync: data version %s", ex.data_version)
            road_network.load(conn, ex.data_version)
            buildings.load(conn, ex.data_version)
            stations.load(conn, ex.data_version, datetime.now(SOFIA), defaults()["match_radius"])
            candidate_sites.load(conn, ex.data_version, defaults())
        except osm.SyncError as e:
            log.error("osm sync failed, last good data stays: %s", e)
            return
        gone = prune_versions(conn, defaults()["keep_weeks"])
        conn.commit()
        osm.remove_files(data_dir() / "osm", gone)


def weather_sync() -> None:
    with psycopg.connect(database_url()) as conn:
        try:
            weather.refresh(conn, defaults(), datetime.now(SOFIA))
            log.info("weather sync done")
        except OSError as e:   # network errors: the stored forecast stays
            conn.rollback()
            log.error("weather sync failed: %s", e)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    scheduler = BlockingScheduler(timezone=SOFIA)
    scheduler.add_job(beat, "interval", seconds=15, args=["sync"])
    # weekly, early Monday; and at install when there is no data yet
    scheduler.add_job(osm_sync, "cron", day_of_week="mon", hour=3, minute=0, max_instances=1, coalesce=True)
    scheduler.add_job(weather_sync, "interval", hours=defaults()["weather_refresh"], max_instances=1,
                      coalesce=True, next_run_time=datetime.now(SOFIA))
    with psycopg.connect(database_url()) as conn:
        try:
            first = newest_version(conn) is None
        except psycopg.errors.UndefinedTable:
            first = True
    if first:
        scheduler.add_job(osm_sync, max_instances=1)
    beat("sync")
    scheduler.start()


if __name__ == "__main__":
    main()
