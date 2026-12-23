"""Sync service: runs the source refreshes on their schedule (data-sync/data)."""
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import psycopg
from apscheduler.schedulers.blocking import BlockingScheduler

from sct.data import weather
from sct.data.quality import QualityError
from sct.db.versions import newest_version, prune_versions, record_fetch
from sct.heartbeat import beat
from sct.parameters import defaults
from sct.settings import data_dir, database_url
from sct.sync import osm
from sct.sync.pipeline import osm_version

SOFIA = ZoneInfo("Europe/Sofia")
log = logging.getLogger("sct.sync")


def osm_sync() -> None:
    with psycopg.connect(database_url()) as conn:
        try:
            osm_version(conn, datetime.now(SOFIA).date())
        except (osm.SyncError, QualityError) as e:
            log.error("osm sync failed, last good data stays: %s", e)    # rule 6
            return
        gone = prune_versions(conn, defaults(conn)["keep_weeks"])
        conn.commit()
        osm.remove_files(data_dir() / "osm", gone)


def weather_sync() -> None:
    with psycopg.connect(database_url()) as conn:
        try:
            weather.refresh(conn, defaults(conn), datetime.now(SOFIA))
            log.info("weather sync done")
        except QualityError as e:   # recorded as a failed fetch by refresh
            log.error("weather sync failed its quality check: %s", e)
        except (OSError, ValueError, KeyError) as e:   # network errors, a broken answer: the stored forecast stays
            conn.rollback()
            record_fetch(conn, weather.SOURCE, datetime.now(SOFIA), status="failed", error=str(e)[:1000])
            conn.commit()
            log.error("weather sync failed: %s", e)


def live_run() -> None:
    """live/logic rule 1: every hour on the hour a job for the worker, which holds the road graph."""
    from sct import jobs
    with psycopg.connect(database_url()) as conn:
        if newest_version(conn) is None:
            return
        jobs.submit(conn, "live", {"now": datetime.now(SOFIA).isoformat()})
        conn.commit()


def housekeeping() -> None:
    from sct import jobs
    with psycopg.connect(database_url()) as conn:
        log.info("old jobs and results deleted: %s", jobs.prune(conn))


def schedule(scheduler, first_install: bool, now: datetime, interval=None) -> None:
    """The table of data-sync/data: OSM weekly, Open-Meteo every weather_refresh hours;
    once-only sources load with the first OSM sync (rule 1)."""
    scheduler.add_job(beat, "interval", seconds=15, args=["sync"], id="heartbeat")
    scheduler.add_job(osm_sync, "cron", day_of_week="mon", hour=3, minute=0, max_instances=1, coalesce=True,
                      id="osm")
    scheduler.add_job(weather_sync, "interval", hours=interval or defaults()["weather_refresh"], max_instances=1,
                      coalesce=True, next_run_time=now, id="weather")
    scheduler.add_job(live_run, "cron", minute=0, max_instances=1, coalesce=True, id="live")
    scheduler.add_job(housekeeping, "cron", hour=4, minute=30, max_instances=1, coalesce=True, id="housekeeping")
    if first_install:
        scheduler.add_job(osm_sync, max_instances=1, id="osm_install", next_run_time=now)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    scheduler = BlockingScheduler(timezone=SOFIA)
    with psycopg.connect(database_url()) as conn:
        try:
            first = newest_version(conn) is None
        except psycopg.errors.UndefinedTable:
            first = True
    with psycopg.connect(database_url()) as conn:
        schedule(scheduler, first, datetime.now(SOFIA), defaults(conn)["weather_refresh"])
    beat("sync")
    scheduler.start()


if __name__ == "__main__":
    main()
