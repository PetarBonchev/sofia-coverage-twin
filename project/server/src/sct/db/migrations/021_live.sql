-- The live twin (live/logic): the headline KPIs of every hourly run (rule 2) and the alerts of each run (rules 3-4).
-- `run_at` is the hour the run was made for ("now"), `at` the hour a value is for (now or one of the next 24).
CREATE TABLE live_kpi (
    run_at       timestamptz NOT NULL,
    at           timestamptz NOT NULL,
    service      text NOT NULL,
    kpi          text NOT NULL,
    value        double precision,
    condition    text NOT NULL,          -- the weather the run used for that hour
    works        integer NOT NULL DEFAULT 0,
    busy         integer NOT NULL DEFAULT 0,
    data_version text NOT NULL,
    PRIMARY KEY (run_at, at, service)
);
CREATE INDEX live_kpi_at ON live_kpi (at, service, run_at DESC);

CREATE TABLE live_alert (
    run_at  timestamptz NOT NULL,
    at      timestamptz NOT NULL,
    service text NOT NULL,
    alert   jsonb NOT NULL,
    PRIMARY KEY (run_at, at, service)
);
