"""Reload a "once" source by hand (data-sync/data rule 1):

    python -m sct.sync.reload districts|population|stations

The new fetch is used by data versions created from now on; existing versions
keep the data they were made with.
"""
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import psycopg

from sct.data import districts, population
from sct.settings import database_url

SOFIA = ZoneInfo("Europe/Sofia")
SOURCES = ("districts", "population")


def reload(conn: psycopg.Connection, source: str, now: datetime | None = None) -> int:
    now = now or datetime.now(SOFIA)
    if source == "districts":
        return districts.load(conn, districts.BORDERS, districts.CENSUS, now)
    if source == "population":
        return population.load(conn, now)
    raise ValueError(f"unknown source {source!r}; one of {', '.join(SOURCES)}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in SOURCES:
        sys.exit(__doc__)
    with psycopg.connect(database_url()) as c:
        print("fetch", reload(c, sys.argv[1]))
