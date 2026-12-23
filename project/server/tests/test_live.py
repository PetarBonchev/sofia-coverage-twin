"""P7-06: the live twin (live/logic rules 1-4 and the example) on the test town."""
from datetime import datetime, timedelta, timezone

import pytest
from starlette.testclient import TestClient

from city_db import store_test_city
from fixture_data import test_city as city
from sct import jobs, live, processes, scenario as S
from sct.api.app import app
from sct.db.versions import record_fetch
from sct.parameters import defaults
from sct.worker import state as W
from test_kpis import fixture_kpi_base

P = defaults()
NOW = datetime(2026, 12, 14, 10, 20, tzinfo=S.SOFIA)          # Monday 10:20; the run is for 10:00
SNOW_AT = datetime(2026, 12, 15, 8, tzinfo=S.SOFIA)           # tomorrow 08:00


def loader(conn, v):
    s = W.load_state(conn, v)
    s.kpi = fixture_kpi_base()
    return s


@pytest.fixture
def town(db_url, db):
    processes.STATE = W.StateCache(loader)
    v, _ = store_test_city(db, city())
    yield db, processes.STATE.get(db, v), v
    processes.STATE = None


def snow_forecast(db, hours):
    """Forecast rows with snow on the ground for the given hours (weather/data rule 5)."""
    fid = record_fetch(db, "open_meteo", NOW)
    for h in hours:
        db.execute("INSERT INTO data.weather_hour VALUES (%s, 'forecast', -2, 0, 0.12, 73, %s) ON CONFLICT (hour) DO UPDATE "
                   "SET snow_depth_m = EXCLUDED.snow_depth_m", (h.astimezone(timezone.utc), fid))
    db.commit()


def stored(db, run_at):
    return db.execute("SELECT at, service, kpi, value, condition FROM live_kpi WHERE run_at = %s ORDER BY at, service",
                      (run_at,)).fetchall()


def test_rule1_now_and_the_next_24_hours_for_both_services_with_their_forecast_weather(town):
    db, state, v = town
    snow_forecast(db, [SNOW_AT - timedelta(hours=1), SNOW_AT])
    out = live.run_hour(db, state, NOW, P)
    run_at = datetime(2026, 12, 14, 10, tzinfo=S.SOFIA)
    assert out["run_at"] == run_at.isoformat() and out["hours"] == 25
    rows = stored(db, run_at)
    assert len(rows) == 25 * 2
    hours = sorted({r[0] for r in rows})
    assert hours[0] == run_at and hours[-1] == run_at + timedelta(hours=24)
    assert all(b - a == timedelta(hours=1) for a, b in zip(hours, hours[1:]))
    assert {r[1] for r in rows} == {"ambulance", "fire"}
    assert {r[2] for r in rows if r[1] == "ambulance"} == {"reached_8"} and {r[2] for r in rows if r[1] == "fire"} == {"reached_10"}
    cond = {r[0]: r[4] for r in rows}
    assert cond[SNOW_AT] == "snow" and cond[SNOW_AT - timedelta(hours=1)] == "snow"     # live weather at a future hour = forecast
    assert cond[run_at] == "clear"                                                      # no data: clear (weather/data rule 3)
    assert live.scenarios(NOW)[3].weather == "live"


def test_rule2_history_is_kept_for_live_history_days(town):
    db, state, v = town
    old = datetime(2026, 12, 7, 9, tzinfo=S.SOFIA)                    # 7 days and 1 hour before the run
    kept = datetime(2026, 12, 7, 10, tzinfo=S.SOFIA)                  # exactly 7 days before
    for t in (old, kept):
        db.execute("INSERT INTO live_kpi VALUES (%s, %s, 'ambulance', 'reached_8', 50, 'clear', 0, 0, %s)", (t, t, v))
    live.run_hour(db, state, NOW, P)
    runs = {r[0] for r in db.execute("SELECT DISTINCT run_at FROM live_kpi")}
    assert old not in runs and kept in runs
    live.run_hour(db, state, NOW, {**P, "live_history_days": 3})
    assert kept not in {r[0] for r in db.execute("SELECT DISTINCT run_at FROM live_kpi")}


def week_before_rows(db, v, values: dict, condition="clear"):
    """The runs of a week earlier: for each hour, the run made at that hour."""
    for (at, svc), value in values.items():
        t = at - timedelta(days=7)
        db.execute("INSERT INTO live_kpi VALUES (%s, %s, %s, %s, %s, %s, 0, 0, %s)",
                   (t, t, svc, "reached_8" if svc == "ambulance" else "reached_10", value, condition, v))
    db.commit()


def test_example_and_rules_3_4_snow_tomorrow_morning_raises_an_alert(town):
    db, state, v = town
    snow_forecast(db, [SNOW_AT - timedelta(hours=1), SNOW_AT])
    first = live.run_hour(db, state, NOW, P)                          # the values this week
    assert first["alerts"] == []                                      # nothing a week earlier yet
    run_at = datetime(2026, 12, 14, 10, tzinfo=S.SOFIA)
    now_vals = {(r[0], r[1]): r[3] for r in stored(db, run_at)}
    at9 = SNOW_AT + timedelta(hours=1)
    week_before_rows(db, v, {
        (SNOW_AT, "ambulance"): now_vals[(SNOW_AT, "ambulance")] + 9,          # 9 points below last week
        (at9, "ambulance"): now_vals[(at9, "ambulance")] + 5,                  # exactly 5: not more than 5
        (SNOW_AT, "fire"): now_vals[(SNOW_AT, "fire")] + 1,
    })
    out = live.run_hour(db, state, NOW, P)
    assert [(a["service"], a["at"]) for a in out["alerts"]] == [("ambulance", SNOW_AT.isoformat())]
    a = out["alerts"][0]
    assert a["kpi"] == "reached_8" and a["drop_pp"] == 9.0 and a["value"] == now_vals[(SNOW_AT, "ambulance")]
    assert a["causes"] == {"weather": {"now": "snow", "before": "clear"}}               # rule 4: what differs
    assert a["params"] == {"service": "ambulance", "hour": "08:00", "day": "tomorrow", "kpi": "reached_8",
                           "value": a["value"], "week_before": a["week_before"], "drop_pp": 9.0, "cause": "weather", "weather": "snow"}
    assert a["recommend"] == {"service": "ambulance", "mode": "move", "k": 2,
                              "scenario": {"time": SNOW_AT.isoformat(), "weather": "live"}}  # rule 4: recommend moves
    assert S.parse(a["recommend"]["scenario"]).time == SNOW_AT
    stored_alerts = db.execute("SELECT alert FROM live_alert WHERE run_at = %s", (run_at,)).fetchall()
    assert [r[0]["service"] for r in stored_alerts] == ["ambulance"]
    assert live.run_hour(db, state, NOW, {**P, "alert_drop_pp": 10})["alerts"] == []   # the threshold is a parameter


def test_hourly_job_and_the_view_for_the_app(town, monkeypatch):
    db, state, v = town
    client = TestClient(app)
    r = client.post("/api/v1/processes/live/execution", json={"inputs": {"now": NOW.isoformat()}})
    assert r.status_code == 201, r.text
    assert jobs.run_next(db)
    assert client.get(f"/api/v1/jobs/{r.json()['job_id']}").json()["status"] == "done"
    # a run an hour earlier gives the past hour
    live.run_hour(db, state, NOW - timedelta(hours=1), P)
    view = live.view(db, NOW, "ambulance")
    s = view["series"]["ambulance"]
    assert view["run_at"] == datetime(2026, 12, 14, 10, tzinfo=S.SOFIA).isoformat()
    assert [x["kind"] for x in s].count("past") == 1 and [x["kind"] for x in s].count("now") == 1
    assert [x["kind"] for x in s].count("forecast") == 24
    assert s[0]["at"] == datetime(2026, 12, 14, 9, tzinfo=S.SOFIA).isoformat()
    # an hour later, before the next run: each hour once; 10:00 is now past, 11:00 is now
    later = live.view(db, NOW + timedelta(hours=1), "ambulance")["series"]["ambulance"]
    ats = [x["at"] for x in later]
    assert len(ats) == len(set(ats))
    assert [x["kind"] for x in later[:3]] == ["past", "past", "now"]
    assert later[2]["at"] == datetime(2026, 12, 14, 11, tzinfo=S.SOFIA).isoformat() and len(later) == 2 + 24
    monkeypatch.setattr(live, "hour_of", lambda t: datetime(2026, 12, 14, 10, tzinfo=S.SOFIA))
    body = client.get("/api/v1/live?service=fire").json()
    assert set(body["series"]) == {"fire"} and len(body["series"]["fire"]) == 26
    assert client.get("/api/v1/live?service=police").status_code == 400


def test_the_sync_service_submits_the_run_every_hour_on_the_hour():
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    from sct.sync.__main__ import schedule
    s = BackgroundScheduler(timezone=S.SOFIA)
    schedule(s, first_install=False, now=NOW)
    t = {j.id: j for j in s.get_jobs()}["live"].trigger
    assert isinstance(t, CronTrigger)
    nxt = t.get_next_fire_time(None, NOW)
    assert (nxt.hour, nxt.minute) == (11, 0)
    assert t.get_next_fire_time(None, nxt + timedelta(seconds=1)) - nxt == timedelta(hours=1)


@pytest.mark.parametrize("now", ["2026-03-28T20:00+02:00", "2026-10-24T20:00+03:00"])
def test_rule1_live_hours_are_25_in_a_row_when_the_clocks_change(now):
    at = [s.time.astimezone(timezone.utc) for s in live.scenarios(datetime.fromisoformat(now))]
    assert [b - a for a, b in zip(at, at[1:])] == [timedelta(hours=1)] * 24
