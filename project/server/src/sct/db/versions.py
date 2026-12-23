"""Data versions and provenance (data-sync/data rules 2-4, 6, 7)."""
from __future__ import annotations

from datetime import date, datetime

import psycopg


def record_fetch(conn: psycopg.Connection, source: str, fetched_at: datetime, ref: str | None = None,
                 status: str = "ok", error: str | None = None) -> int:
    """Store one load of a source with its fetch time (rule 7). Returns the fetch id."""
    if fetched_at.tzinfo is None:
        raise ValueError("fetched_at needs a time zone")
    row = conn.execute(
        "INSERT INTO source_fetch (source, fetched_at, ref, status, error) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (source, fetched_at, ref, status, error),
    ).fetchone()
    return row[0]


def create_version(conn: psycopg.Connection, osm_fetch_id: int, on: date, ready: bool = True) -> str:
    """An OSM sync creates a new data version (rule 2).

    The version holds the given OSM fetch and the newest good fetch of every
    other source at this moment. Failed fetches are never part of a version,
    so the last good data stays (rule 6). `ready=False`: nobody uses it until its data is loaded.
    """
    status, source = conn.execute("SELECT status, source FROM source_fetch WHERE id = %s", (osm_fetch_id,)).fetchone()
    if status != "ok":
        raise ValueError("a failed fetch cannot make a data version")
    version_id = on.isoformat()
    conn.execute("INSERT INTO data_version (id, ready) VALUES (%s, %s)", (version_id, ready))
    conn.execute(
        """
        INSERT INTO data_version_fetch (data_version, source, fetch_id)
        SELECT %(v)s, source, id FROM (
            SELECT DISTINCT ON (source) source, id FROM source_fetch
            WHERE status = 'ok' AND source <> %(osm)s
            ORDER BY source, fetched_at DESC, id DESC
        ) newest
        UNION ALL SELECT %(v)s, %(osm)s, %(fid)s
        """,
        {"v": version_id, "osm": source, "fid": osm_fetch_id},
    )
    return version_id


def newest_version(conn: psycopg.Connection) -> str | None:
    row = conn.execute("SELECT id FROM data_version WHERE ready ORDER BY id DESC LIMIT 1").fetchone()
    return row[0] if row else None


def prune_versions(conn: psycopg.Connection, keep_weeks: int) -> list[str]:
    """Keep the newest `keep_weeks` versions (rule 3) and any version a saved
    scenario uses (rule 4); delete the rest. Returns the deleted ids."""
    rows = conn.execute(
        """
        DELETE FROM data_version v
        WHERE v.id NOT IN (SELECT id FROM data_version ORDER BY id DESC LIMIT %s)
          AND NOT EXISTS (SELECT 1 FROM scenario s WHERE s.data_version = v.id AND s.saved)
        RETURNING v.id
        """,
        (keep_weeks,),
    ).fetchall()
    return sorted(r[0] for r in rows)


def tables_missing_provenance(conn: psycopg.Connection) -> list[str]:
    """Tables in schema `data` without a NOT NULL `fetch_id` that references source_fetch (rule 7)."""
    rows = conn.execute(
        """
        SELECT t.table_name FROM information_schema.tables t
        WHERE t.table_schema = 'data' AND t.table_type = 'BASE TABLE'
          AND NOT EXISTS (
            SELECT 1 FROM information_schema.columns c
            JOIN information_schema.key_column_usage k
              ON k.table_schema = c.table_schema AND k.table_name = c.table_name AND k.column_name = c.column_name
            JOIN information_schema.referential_constraints r ON r.constraint_name = k.constraint_name
            JOIN information_schema.constraint_column_usage u ON u.constraint_name = r.unique_constraint_name
            WHERE c.table_schema = 'data' AND c.table_name = t.table_name
              AND c.column_name = 'fetch_id' AND c.is_nullable = 'NO' AND u.table_name = 'source_fetch'
          )
        ORDER BY 1
        """
    ).fetchall()
    return [r[0] for r in rows]
