"""Base crews per station, set by the user in Settings (core/data/stations rule 3)."""
from __future__ import annotations

import psycopg

from sct.db.versions import newest_version
from sct.errors import ApiError

MAX_CREWS = 50


def allocate(stations, count):
    """Largest remainder, stable station ID breaks ties."""
    rows = sorted((r["id"], r["crews_total"]) for r in stations if r["service"] == "ambulance")
    if not rows:
        return {}
    if not sum(n for _, n in rows):
        rows = [(i, 1) for i, _ in rows]
    total = sum(n for _, n in rows)
    out = {i: n * count // total for i, n in rows}
    for i, _ in sorted(rows, key=lambda a: (-(a[1] * count % total), a[0]))[: count - sum(out.values())]:
        out[i] += 1
    return out


def base_crews(conn: psycopg.Connection) -> dict[str, int]:
    return dict(
        conn.execute("SELECT station_id, crews_total FROM station_crews ORDER BY station_id").fetchall()
    )


def with_base_crews(stations: list[dict], overrides: dict[str, int]) -> list[dict]:
    return [{**s, "crews_total": overrides.get(s["id"], s["crews_total"])} for s in stations]


def shift_crews(conn, version):
    from sct.parameters import defaults
    if not conn.execute("SELECT 1 FROM data.hospital WHERE data_version=%s LIMIT 1", (version,)).fetchone():
        return {}
    rows = conn.execute("SELECT id, service, crews_total FROM data.station WHERE data_version=%s", (version,))
    return allocate([dict(id=i, service=svc, crews_total=n) for i, svc, n in rows],
                    defaults(conn)["ambulance_crews_on_duty"])


def stations(conn: psycopg.Connection) -> dict:
    """The stations of the newest data version with list and effective crews, and the OSM check."""
    v = newest_version(conn)
    if v is None:
        return {"data_version": None, "stations": [], "differences": []}
    over = base_crews(conn)
    rows = conn.execute(
        "SELECT s.id, s.service, s.name, s.crews_total, ST_X(s.geom), ST_Y(s.geom), c.kind, c.distance_m "
        "FROM data.station s LEFT JOIN data.station_check c ON c.data_version = s.data_version AND c.station_id = s.id "
        "WHERE s.data_version = %s ORDER BY s.service, s.id", (v,)).fetchall()
    shift = shift_crews(conn, v)
    diffs = conn.execute(
        "SELECT kind, service, station_id, osm_id, osm_name, ST_X(geom), ST_Y(geom) FROM data.station_check "
        "WHERE data_version = %s AND kind <> 'matched' ORDER BY kind, service, coalesce(station_id, osm_id)",
        (v,)).fetchall()
    return {
        "data_version": v,
        "stations": [{"id": r[0], "service": r[1], "name": r[2], "crews_list": shift.get(r[0],r[3]),
                      "crews_total": over.get(r[0], shift.get(r[0], r[3])), "location": [r[4], r[5]],
                      "check": r[6], "distance_m": r[7]} for r in rows],
        "differences": [{"kind": r[0], "service": r[1], "station_id": r[2], "osm_id": r[3], "osm_name": r[4],
                         "location": [r[5], r[6]]} for r in diffs],
    }


def set_crews(conn: psycopg.Connection, station_id: str, crews: int | None) -> dict:
    """Set the base crews of a station; None goes back to the repo list's number."""
    v = newest_version(conn)
    known = v is not None and conn.execute(
        "SELECT 1 FROM data.station WHERE data_version = %s AND id = %s", (v, station_id)).fetchone()
    if not known:
        raise ApiError(404, "station_not_found", {"id": station_id})
    if crews is None:
        conn.execute("DELETE FROM station_crews WHERE station_id = %s", (station_id,))
    else:
        if not isinstance(crews, int) or isinstance(crews, bool) or not 0 <= crews <= MAX_CREWS:
            raise ApiError(400, "invalid_crews", {"field": "crews_total", "max": MAX_CREWS})
        conn.execute(
            "INSERT INTO station_crews (station_id, crews_total) VALUES (%s, %s) "
            "ON CONFLICT (station_id) DO UPDATE SET crews_total = EXCLUDED.crews_total, updated_at = now()",
            (station_id, crews))
    conn.execute("UPDATE model_settings SET revision = revision + 1")
    conn.commit()
    return next(s for s in stations(conn)["stations"] if s["id"] == station_id)
