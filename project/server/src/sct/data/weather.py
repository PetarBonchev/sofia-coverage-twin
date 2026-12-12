"""Weather per hour from Open-Meteo (weather/data, core/logic/travel-time/weather)."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import psycopg

from sct.db.versions import record_fetch

SOFIA = ZoneInfo("Europe/Sofia")
LAT, LON = 42.6977, 23.3219            # city centre
FIELDS = "temperature_2m,precipitation,snow_depth,weather_code"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
SOURCE = "open_meteo"
CONDITIONS = ("clear", "rain", "heavy_rain", "snow", "ice", "fog")


@dataclass
class Hour:
    hour: datetime                      # aware, UTC
    temperature_c: float | None
    precipitation_mm: float | None
    snow_depth_m: float | None
    weather_code: int | None


def url(kind: str, params: dict, start: date | None = None, end: date | None = None) -> str:
    q = {"latitude": LAT, "longitude": LON, "elevation": params["weather_elevation"], "hourly": FIELDS,
         "timezone": "Europe/Sofia"}
    if kind == "forecast":
        q["forecast_days"] = params["weather_forecast_days"]
        base = FORECAST_URL
    else:
        q["start_date"], q["end_date"] = start.isoformat(), end.isoformat()
        base = ARCHIVE_URL
    return base + "?" + urllib.parse.urlencode(q, safe=",")


def parse(body: dict) -> list[Hour]:
    """Open-Meteo hourly arrays → hours. Local times are read in the zone the answer names."""
    tz = ZoneInfo(body.get("timezone", "Europe/Sofia"))
    h = body["hourly"]
    out = []
    for i, t in enumerate(h["time"]):
        local = datetime.fromisoformat(t).replace(tzinfo=tz)
        code = h["weather_code"][i]
        out.append(Hour(local.astimezone(timezone.utc), h["temperature_2m"][i], h["precipitation"][i],
                        h["snow_depth"][i], int(code) if code is not None else None))
    return out


def fetch(u: str) -> dict:
    with urllib.request.urlopen(u, timeout=60) as r:
        return json.loads(r.read())


def store(conn: psycopg.Connection, kind: str, hours: list[Hour], fetched_at: datetime, ref: str) -> int:
    """Rules 1, 2, 4: the fetched hours replace the stored ones; each keeps its fetch."""
    fid = record_fetch(conn, SOURCE, fetched_at, ref=ref)
    for x in hours:
        conn.execute(
            """INSERT INTO data.weather_hour VALUES (%s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (hour) DO UPDATE SET kind = EXCLUDED.kind, temperature_c = EXCLUDED.temperature_c,
                 precipitation_mm = EXCLUDED.precipitation_mm, snow_depth_m = EXCLUDED.snow_depth_m,
                 weather_code = EXCLUDED.weather_code, fetch_id = EXCLUDED.fetch_id""",
            (x.hour, kind, x.temperature_c, x.precipitation_mm, x.snow_depth_m, x.weather_code, fid))
    conn.commit()
    return fid


def refresh(conn: psycopg.Connection, params: dict, now: datetime, get=fetch) -> None:
    """Every `weather_refresh`: the 7-day forecast, plus the archive for past
    hours that still hold forecast values."""
    from sct.data import quality
    u = url("forecast", params)
    hours = parse(get(u))
    checks = quality.weather(sum(1 for h in hours if h.hour >= now), params)
    if quality.failed(checks):      # core/data/quality rule 2: the stored forecast stays
        fid = record_fetch(conn, SOURCE, now, ref=u, status="failed", error="quality: forecast_hours")
        quality.record(conn, fid, None, checks)
        conn.commit()
        raise quality.QualityError(checks)
    fid = store(conn, "forecast", hours, now, u)
    quality.record(conn, fid, None, checks)
    conn.commit()
    first = conn.execute("SELECT min(hour) FROM data.weather_hour WHERE kind = 'forecast' AND hour < %s",
                         (now - timedelta(days=2),)).fetchone()[0]
    if first is not None:                # the archive lags about two days
        u = url("archive", params, first.astimezone(SOFIA).date(), (now - timedelta(days=2)).astimezone(SOFIA).date())
        past = [h for h in parse(get(u)) if h.hour < now - timedelta(days=2)]
        store(conn, "archive", past, now, u)


def condition_of(hour: Hour, precip_lookback_mm: float, factor: dict, p: dict) -> str:
    """Rules 5-7. `precip_lookback_mm`: precipitation summed over the
    `ice_lookback` hours ending with this one."""
    true = []
    if (hour.snow_depth_m or 0) >= p["snow_depth_min"]:
        true.append("snow")
    if hour.temperature_c is not None and hour.temperature_c <= p["ice_temp_max"] \
            and precip_lookback_mm >= p["ice_precip_min"]:
        true.append("ice")
    precip = hour.precipitation_mm or 0
    if precip >= p["heavy_rain_min"]:
        true.append("heavy_rain")
    if precip >= p["rain_min"]:
        true.append("rain")
    if hour.weather_code in p["fog_weather_codes"]:
        true.append("fog")
    if not true:
        return "clear"
    return min(true, key=lambda c: factor[c])


def conditions(hours: list[Hour], p: dict) -> dict[datetime, str]:
    """Condition for each hour of a continuous hourly series."""
    hours = sorted(hours, key=lambda h: h.hour)
    out = {}
    for i, h in enumerate(hours):
        start = h.hour - timedelta(hours=p["ice_lookback"] - 1)
        look = sum((x.precipitation_mm or 0) for x in hours[max(0, i - p["ice_lookback"] + 1):i + 1] if x.hour >= start)
        out[h.hour] = condition_of(h, look, p["weather_factor"], p)
    return out


def condition_at(conn: psycopg.Connection, at: datetime, p: dict) -> str:
    """The condition for the hour of `at`; `clear` when there is no data (rule 3)."""
    hour = at.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    rows = conn.execute(
        "SELECT hour, temperature_c, precipitation_mm, snow_depth_m, weather_code FROM data.weather_hour "
        "WHERE hour BETWEEN %s AND %s ORDER BY hour",
        (hour - timedelta(hours=p["ice_lookback"] - 1), hour)).fetchall()
    hours = [Hour(*r) for r in rows]
    if not hours or hours[-1].hour != hour:
        return "clear"
    return conditions(hours, p)[hour]


def scenario_condition(conn: psycopg.Connection, weather: str, at: datetime, p: dict) -> str:
    """Rule 8: a condition the user set wins over the data; `live` reads the data."""
    if weather != "live":
        if weather not in CONDITIONS:
            raise ValueError(weather)
        return weather
    return condition_at(conn, at, p)
