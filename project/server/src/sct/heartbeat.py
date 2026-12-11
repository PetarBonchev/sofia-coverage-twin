"""Liveness for the long-running services without a port (worker, sync).

Each loop calls `beat(name)`; the container health check runs
`python -m sct.heartbeat <name>`, which fails when the last beat is too old
or the database cannot be reached.
"""
import os
import sys
import time

import psycopg

from sct.settings import database_url, heartbeat_dir

MAX_AGE_S = 60


def _path(name: str) -> str:
    return os.path.join(heartbeat_dir(), f"sct-{name}.beat")


def beat(name: str) -> None:
    with open(_path(name), "w") as f:
        f.write(str(time.time()))


def age_s(name: str) -> float | None:
    try:
        return time.time() - os.path.getmtime(_path(name))
    except FileNotFoundError:
        return None


def db_ok() -> bool:
    try:
        with psycopg.connect(database_url(), connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        return True
    except psycopg.Error:
        return False


def main(argv: list[str]) -> int:
    name = argv[1]
    age = age_s(name)
    if age is None or age > MAX_AGE_S:
        print(f"{name}: no recent heartbeat")
        return 1
    if not db_ok():
        print(f"{name}: database unreachable")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
