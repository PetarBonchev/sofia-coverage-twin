"""Apply the SQL files in migrations/ in name order, once each."""
from importlib import resources

import psycopg

from sct.settings import database_url


def migrate(conn: psycopg.Connection) -> list[str]:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migration (name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
    done = {r[0] for r in conn.execute("SELECT name FROM schema_migration")}
    files = sorted(f for f in resources.files("sct.db.migrations").iterdir() if f.name.endswith(".sql"))
    applied = []
    for f in files:
        if f.name in done:
            continue
        conn.execute(f.read_text(encoding="utf-8"))
        conn.execute("INSERT INTO schema_migration (name) VALUES (%s)", (f.name,))
        applied.append(f.name)
    conn.commit()
    return applied


if __name__ == "__main__":
    with psycopg.connect(database_url()) as c:
        print("applied:", migrate(c) or "nothing")
