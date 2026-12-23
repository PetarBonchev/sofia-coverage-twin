"""The live twin (live/logic rules 1-4): every hour the `now` scenario and the next 24 hours with their
forecast weather, the headline KPIs kept as history, and alerts when coverage drops against last week."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.types.json import Jsonb

from sct import compute, scenario as S
from sct.logic import kpis as K

HOURS_AHEAD = 24
SERVICES = compute.SERVICES


def hour_of(t: datetime) -> datetime:
    return t.astimezone(S.SOFIA).replace(minute=0, second=0, microsecond=0)


def scenarios(now: datetime) -> list[S.Scenario]:
    """Rule 1: `now` (current hour, live weather, current stations) and each of the next 24 hours; live
    weather at a future hour is its forecast (weather/data)."""
    h = hour_of(now).astimezone(timezone.utc)          # in UTC: Sofia's clock skips or repeats an hour twice a year
    return [S.parse({"time": (h + timedelta(hours=k)).isoformat(), "weather": "live"}) for k in range(HOURS_AHEAD + 1)]


def _busy(s: S.Scenario) -> int:
    return sum(c.busy for c in s.stations if c.action == "set_crews")


def run_hour(conn: psycopg.Connection, state, now: datetime, p: dict, base_crews: dict | None = None,
             report=lambda x: None, pause=lambda: None) -> dict:
    """Rules 1-3: run the 25 scenarios, keep their headline KPIs, prune old history and raise alerts.
    `pause` is called between the scenarios, for work that should not wait for all of them."""
    run_at = hour_of(now)
    rows = []
    for k, s in enumerate(scenarios(now)):
        if k:
            pause()
        kp = K.rounded(compute.scenario_kpis(conn, state, s, base_crews))
        cond = compute.resolve_weather(conn, s, s.params())
        for svc in SERVICES:
            key = kp["headline"][svc]
            rows.append((run_at, s.time, svc, key, kp["city"][svc][key], cond, len(s.works), _busy(s), state.data_version))
        report((k + 1) / (HOURS_AHEAD + 1) * 0.9)
    conn.execute("DELETE FROM live_kpi WHERE run_at = %s", (run_at,))
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO live_kpi (run_at, at, service, kpi, value, condition, works, busy, data_version) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)", rows)
    # rule 2: history is kept for live_history_days
    conn.execute("DELETE FROM live_kpi WHERE run_at < %s", (run_at - timedelta(days=p["live_history_days"]),))
    conn.execute("DELETE FROM live_alert WHERE run_at < %s", (run_at - timedelta(days=p["live_history_days"]),))
    found = alerts(conn, run_at, rows, p)
    conn.execute("DELETE FROM live_alert WHERE run_at = %s", (run_at,))
    for a in found:
        conn.execute("INSERT INTO live_alert (run_at, at, service, alert) VALUES (%s, %s, %s, %s)",
                     (run_at, datetime.fromisoformat(a["at"]), a["service"], Jsonb(a)))
    conn.commit()
    return {"run_at": run_at.isoformat(), "hours": HOURS_AHEAD + 1, "alerts": found}


def week_before(conn: psycopg.Connection, at: datetime, service: str):
    """The value for the same hour one week earlier: from the latest run made by that hour (the `now` run,
    or the last forecast if that run is missing)."""
    return conn.execute(
        "SELECT kpi, value, condition, works, busy FROM live_kpi WHERE at = %s AND service = %s AND run_at <= %s "
        "ORDER BY run_at DESC LIMIT 1", (at - timedelta(days=7), service, at - timedelta(days=7))).fetchone()


def alerts(conn: psycopg.Connection, run_at: datetime, rows: list[tuple], p: dict) -> list[dict]:
    """Rules 3-4: a headline KPI more than alert_drop_pp below the same hour a week earlier; the alert names
    the service, the hour, the KPI and what differs from the week before, and offers recommend in move mode."""
    out = []
    for _, at, svc, key, value, cond, works, busy, _v in rows:
        old = week_before(conn, at, svc)
        if old is None or old[0] != key or old[1] is None or value is None:
            continue
        drop = old[1] - value
        if drop <= p["alert_drop_pp"]:
            continue
        causes = {}
        if cond != old[2]:
            causes["weather"] = {"now": cond, "before": old[2]}
        if works != old[3]:
            causes["works"] = {"now": works, "before": old[3]}
        if busy != old[4]:
            causes["busy_crews"] = {"now": busy, "before": old[4]}
        local = at.astimezone(S.SOFIA)
        day = (local.date() - run_at.astimezone(S.SOFIA).date()).days
        out.append({
            "service": svc, "at": local.isoformat(), "kpi": key, "value": value, "week_before": old[1],
            "drop_pp": round(drop, 1), "causes": causes,
            "message_key": "live.alert",
            "params": {"service": svc, "hour": f"{local:%H:%M}", "day": "today" if day == 0 else "tomorrow",
                       "kpi": key, "value": value, "week_before": old[1], "drop_pp": round(drop, 1),
                       "cause": next(iter(causes), None), "weather": cond},
            "recommend": {"service": svc, "mode": "move", "k": 2,
                          "scenario": {"time": local.isoformat(), "weather": "live"}},
        })
    return out


def view(conn: psycopg.Connection, now: datetime, service: str | None = None) -> dict:
    """For the app (rule 5): the headline KPI for the past 24 hours (what each hour's own run found) and the
    next 24 hours (the latest run), and the alerts of the latest run."""
    h = hour_of(now)
    latest = conn.execute("SELECT max(run_at) FROM live_kpi WHERE run_at <= %s", (h,)).fetchone()[0]
    svcs = [service] if service else list(SERVICES)
    out = {"run_at": latest.astimezone(S.SOFIA).isoformat() if latest else None, "now": h.isoformat(), "series": {}, "alerts": []}
    for svc in svcs:
        past = conn.execute(
            "SELECT DISTINCT ON (at) at, kpi, value FROM live_kpi WHERE service = %s AND at >= %s AND at < %s AND run_at <= at "
            "ORDER BY at, run_at DESC", (svc, h - timedelta(hours=HOURS_AHEAD), h)).fetchall()
        # the latest run may be from an earlier hour: what it says for hours gone by is not the future
        ahead = conn.execute("SELECT at, kpi, value FROM live_kpi WHERE service = %s AND run_at = %s AND at >= %s ORDER BY at",
                             (svc, latest, h)).fetchall() if latest else []
        out["series"][svc] = ([{"at": a.astimezone(S.SOFIA).isoformat(), "kpi": k, "value": v, "kind": "past"} for a, k, v in past]
                              + [{"at": a.astimezone(S.SOFIA).isoformat(), "kpi": k, "value": v,
                                  "kind": "now" if a == h else "forecast"} for a, k, v in ahead])
    if latest:
        out["alerts"] = [r[0] for r in conn.execute(
            "SELECT alert FROM live_alert WHERE run_at = %s AND service = ANY(%s) ORDER BY at, service", (latest, svcs))]
    return out
