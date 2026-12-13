"""One OSM sync with everything that hangs off it (data-sync/data rules 2, 5, 6)."""
from __future__ import annotations

import logging
from datetime import date, datetime
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

import psycopg

from sct.data import (buildings, candidate_sites, districts, hospitals, landuse, population, presets, quality, road_network,
                      stations, trees)
from sct.db.versions import newest_version
from sct.parameters import defaults
from sct.settings import data_dir
from sct.sync import osm

SOFIA = ZoneInfo("Europe/Sofia")
log = logging.getLogger("sct.sync")


def dated_url(on: date) -> str:
    """Geofabrik keeps dated extracts (recent days and every 1 January)."""
    return f"https://download.geofabrik.de/europe/bulgaria/bulgaria-{on:%y%m%d}.osm.pbf"


def osm_version(conn: psycopg.Connection, on: date, source: str | Path = osm.GEOFABRIK_URL,
                osm_dir: Path | None = None, now: datetime | None = None) -> str:
    """Rule 2: an OSM sync creates a data version and loads everything derived from it.
    Raises osm.SyncError when the download or cut fails; the last good data stays (rule 6)."""
    now = now or datetime.now(SOFIA)
    if districts.ensure_loaded(conn, now):
        log.info("districts loaded")
    if population.ensure_loaded(conn, now):
        log.info("population points loaded")
    ex = osm.sync(conn, osm_dir or data_dir() / "osm", on, source)
    log.info("osm sync: data version %s", ex.data_version)
    p = defaults(conn)
    v = ex.data_version
    road_network.load(conn, v)
    buildings.load(conn, v)
    stations.load(conn, v, now, p["match_radius"])
    # core/data/quality rules 1-2: checked before the version is used; a fail drops it
    checks = quality.roads(conn, v, p) + quality.buildings(conn, v, p) + quality.stations(conn, v, p)
    quality.record(conn, ex.fetch_id, v, checks)
    conn.commit()
    if quality.failed(checks):
        err = quality.QualityError(checks)
        conn.execute("DELETE FROM data_version WHERE id = %s", (v,))
        conn.execute("UPDATE source_fetch SET status = 'failed', error = %s WHERE id = %s",
                     (("quality: " + str(err))[:1000], ex.fetch_id))
        conn.commit()
        osm.remove_files(ex.path.parent.parent, [v])
        log.error("osm load failed its quality checks, last good data stays: %s", err)
        raise osm.SyncError(f"quality: {err}")
    hospitals.load(conn, v, p["match_radius"])
    candidate_sites.load(conn, v, p)
    landuse.load(conn, v)
    trees.load(conn, v)
    presets.load(conn, v, p)
    return v


def resolve(conn: psycopg.Connection, wanted: str,
            restore: Callable[[psycopg.Connection, date], str] | None = None) -> tuple[str | None, dict | None]:
    """Rule 5: the version a link needs. If it is gone, download the OSM data for that date
    again; if that fails, use the newest version and say so."""
    if conn.execute("SELECT 1 FROM data_version WHERE id = %s", (wanted,)).fetchone():
        return wanted, None
    restore = restore or (lambda c, d: osm_version(c, d, dated_url(d)))
    try:
        on = date.fromisoformat(wanted)
        return restore(conn, on), None
    except (ValueError, osm.SyncError, OSError) as e:
        conn.rollback()
        log.warning("version %s could not be restored: %s", wanted, e)
    used = newest_version(conn)
    return used, {"code": "data_version_gone", "message_key": "notice.data_version_gone",
                  "params": {"wanted": wanted, "used": used}}
