"""Age of the data per group, for the Data section of the left panel (data-sync/data rule 6)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import psycopg

from sct.data import weather
from sct.parameters import defaults

# group → (source in source_fetch, sync interval or None for "once")
def groups(p: dict) -> dict[str, tuple[str, timedelta | None]]:
    return {
        "roads": ("osm", timedelta(days=7)),
        "weather": (weather.SOURCE, timedelta(hours=p["weather_refresh"])),
        "population": ("population", None),
        "districts": ("districts", None),
    }


def status(conn: psycopg.Connection, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    out = []
    for group, (source, interval) in groups(defaults(conn)).items():
        good, failed = conn.execute(
            "SELECT max(fetched_at) FILTER (WHERE status = 'ok'), max(fetched_at) FILTER (WHERE status = 'failed') "
            "FROM source_fetch WHERE source = %s", (source,)).fetchone()
        age = (now - good).total_seconds() if good else None
        out.append({
            "group": group,
            "source": source,
            "fetched_at": good.isoformat() if good else None,
            "age_s": int(age) if age is not None else None,
            "interval_s": int(interval.total_seconds()) if interval else None,
            # past the sync interval → shown in the warning colour
            "stale": bool(interval and (good is None or now - good > interval)),
            "last_failure": failed.isoformat() if failed and (good is None or failed > good) else None,
        })
    return out


# data-sync/data table: every source, how and how often (None = once)
SOURCES = [
    ("osm", "geofabrik", timedelta(days=7)),
    ("station_list", "repo_list", timedelta(days=7)),
    ("population", "file", None),
    ("districts", "file", None),
    ("congestion", "repo_table", None),
    ("open_meteo", "api", None),          # interval from weather_refresh
    ("routes_api", "api", None),
]


def sources(conn: psycopg.Connection, now: datetime | None = None) -> dict:
    """The Data sources screen: per source its last good fetch, age and last failure (rules 6-7)."""
    now = now or datetime.now(timezone.utc)
    p = defaults(conn)
    out = []
    for source, how, interval in SOURCES:
        if source == "open_meteo":
            interval = timedelta(hours=p["weather_refresh"])
        good, failed, err = conn.execute(
            "SELECT max(fetched_at) FILTER (WHERE status = 'ok'), max(fetched_at) FILTER (WHERE status = 'failed'), "
            "(SELECT error FROM source_fetch f2 WHERE f2.source = %s AND f2.status = 'failed' "
            " ORDER BY fetched_at DESC LIMIT 1) FROM source_fetch WHERE source = %s", (source, source)).fetchone()
        failing = bool(failed and (good is None or failed > good))
        out.append({
            "source": source, "how": how,
            "interval_s": int(interval.total_seconds()) if interval else None,
            "fetched_at": good.isoformat() if good else None,
            "age_s": int((now - good).total_seconds()) if good else None,
            "stale": bool(interval and good and now - good > interval),
            "status": "failed" if failing else ("ok" if good else ("in_repo" if how == "repo_table" else "never")),
            "last_failure": failed.isoformat() if failing else None,
            "error": err if failing else None,
        })
    versions = [{"id": r[0], "saved_scenarios": r[1]} for r in conn.execute(
        "SELECT v.id, count(s.id) FROM data_version v LEFT JOIN scenario s ON s.data_version = v.id AND s.saved "
        "GROUP BY v.id ORDER BY v.id DESC")]
    return {"sources": out, "versions": versions, "keep_weeks": p["keep_weeks"]}
