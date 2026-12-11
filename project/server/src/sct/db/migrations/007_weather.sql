-- Hourly weather for Sofia (weather/data). One row per hour; a newer fetch
-- replaces the row (rule 1). Times are stored in UTC.
CREATE TABLE data.weather_hour (
    hour             timestamptz PRIMARY KEY,
    kind             text NOT NULL CHECK (kind IN ('forecast', 'archive')),
    temperature_c    double precision,
    precipitation_mm double precision,
    snow_depth_m     double precision,
    weather_code     integer,
    fetch_id         bigint NOT NULL REFERENCES source_fetch(id)
);
