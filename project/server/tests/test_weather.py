"""weather/data rules 1-9 and examples, against recorded Open-Meteo answers."""
from datetime import datetime, timedelta, timezone

import pytest

from fixture_data import recorded
from sct.data import weather as w
from sct.parameters import defaults

P = defaults()
UTC = timezone.utc


def H(t, temp=5.0, precip=0.0, snow=0.0, code=0):
    return w.Hour(t, temp, precip, snow, code)


T0 = datetime(2026, 1, 10, 12, tzinfo=UTC)


def test_example_snow_two_days_after_snowfall():
    hours = [H(T0 - timedelta(hours=i), temp=-2, snow=0.05) for i in range(48, -1, -1)]
    assert w.conditions(hours, P)[T0] == "snow"


def test_example_heavy_rain_beats_fog():
    assert w.condition_of(H(T0, precip=8, code=45), 8, P["weather_factor"], P) == "heavy_rain"


@pytest.mark.parametrize("hour, look, want", [
    (H(T0, precip=0.5), 0.5, "rain"),
    (H(T0, precip=0.4), 0.4, "clear"),
    (H(T0, precip=7.6), 7.6, "heavy_rain"),
    (H(T0, code=48), 0, "fog"),
    (H(T0, snow=0.02), 0, "snow"),
    (H(T0, snow=0.019), 0, "clear"),
    (H(T0, temp=0, precip=0), 0.5, "ice"),         # rain earlier in the lookback, now freezing
    (H(T0, temp=0.1, precip=0), 0.5, "clear"),
    (H(T0, temp=-1, snow=0.05), 1.0, "ice"),       # ice (0.70) beats snow (0.75)
])
def test_rules5_6_7_conditions(hour, look, want):
    assert w.condition_of(hour, look, P["weather_factor"], P) == want


def test_rule5_ice_lookback_is_12_hours():
    rain = H(T0 - timedelta(hours=12), temp=1, precip=1.0)             # 13 hours before → outside
    cold = [H(T0 - timedelta(hours=i), temp=-1) for i in range(11, -1, -1)]
    assert w.conditions([rain] + cold, P)[T0] == "clear"
    rain11 = H(T0 - timedelta(hours=11), temp=1, precip=1.0)           # 12th hour back → inside
    cold11 = [H(T0 - timedelta(hours=i), temp=-1) for i in range(10, -1, -1)]
    assert w.conditions([rain11] + cold11, P)[T0] == "ice"


def test_recorded_answers_parse_with_snow_and_fog():
    f = w.parse(recorded("open_meteo_forecast"))
    assert len(f) == 168 and f[0].hour.tzinfo is not None
    assert f[0].hour == datetime(2026, 12, 10, 22, tzinfo=UTC)          # 00:00 Sofia (UTC+2)
    conds = w.conditions(f, P)
    assert "snow" in set(conds.values())
    fog_hours = [h.hour for h in f if h.weather_code in (45, 48)]
    assert fog_hours                                   # fog in the data, but each such hour has snow or ice too
    assert all(conds[t] in ("snow", "ice") for t in fog_hours)
    a = w.parse(recorded("open_meteo_archive"))
    assert "snow" in set(w.conditions(a, P).values())


def test_rules1_2_4_refresh_replaces_forecast_and_uses_archive(db):
    now = datetime(2026, 12, 11, 12, tzinfo=UTC)
    calls = []

    def get(u):
        calls.append(u)
        return recorded("open_meteo_archive" if "archive" in u else "open_meteo_forecast")

    w.refresh(db, P, now, get)
    n1, kinds = db.execute("SELECT count(*), array_agg(DISTINCT kind) FROM data.weather_hour").fetchone()
    assert n1 == 168 and kinds == ["forecast"]
    assert "elevation=550" in calls[0] and "forecast_days=7" in calls[0]
    # six hours later: the same hours are replaced, not added; fetch times kept
    w.refresh(db, P, now + timedelta(hours=6), get)
    assert db.execute("SELECT count(*) FROM data.weather_hour").fetchone()[0] == 168
    fetched = db.execute("SELECT DISTINCT f.fetched_at FROM data.weather_hour h JOIN source_fetch f ON f.id = h.fetch_id").fetchall()
    assert fetched == [(now + timedelta(hours=6),)]
    # four days later, old forecast hours are past: the archive is asked for them
    calls.clear()
    w.refresh(db, P, now + timedelta(days=4), get)
    assert any("archive" in c for c in calls)


def test_rule3_no_data_is_clear(db):
    assert w.condition_at(db, datetime(2030, 1, 1, tzinfo=UTC), P) == "clear"


def test_rule8_user_weather_wins(db):
    assert w.scenario_condition(db, "snow", datetime(2030, 1, 1, tzinfo=UTC), P) == "snow"
    with pytest.raises(ValueError):
        w.scenario_condition(db, "hail", T0, P)


def test_condition_at_reads_stored_hours(db):
    w.store(db, "forecast", w.parse(recorded("open_meteo_forecast")), datetime(2026, 12, 11, tzinfo=UTC), "x")
    f = w.parse(recorded("open_meteo_forecast"))
    want = w.conditions(f, P)
    some = f[30].hour
    assert w.condition_at(db, some + timedelta(minutes=20), P) == want[some]
