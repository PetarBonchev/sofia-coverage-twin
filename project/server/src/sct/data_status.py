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
    for group, (source, interval) in groups(defaults()).items():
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
