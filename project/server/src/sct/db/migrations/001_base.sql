-- Data versions, provenance and jobs (data-sync/data, core/api/conventions).
CREATE EXTENSION IF NOT EXISTS postgis;

-- Every loaded data table lives in schema `data` and has
-- `fetch_id bigint NOT NULL REFERENCES source_fetch(id)` (data-sync/data rule 7).
CREATE SCHEMA IF NOT EXISTS data;

-- One load of one source: where it came from and when it was fetched.
CREATE TABLE source_fetch (
    id          bigserial PRIMARY KEY,
    source      text        NOT NULL,
    fetched_at  timestamptz NOT NULL,
    ref         text,                       -- URL, file name or API call
    status      text        NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'failed')),
    error       text
);
CREATE INDEX fetch_source_idx ON source_fetch (source, fetched_at DESC);

-- A data version is the set of all stored data at the moment of one OSM sync
-- (data-sync/data rule 2): the newest good fetch of every source at that moment.
CREATE TABLE data_version (
    id          text PRIMARY KEY,           -- the OSM sync date, e.g. 2026-12-07
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE data_version_fetch (
    data_version text   NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    source       text   NOT NULL,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id),
    PRIMARY KEY (data_version, source)
);

-- Scenarios: only `saved` ones hold a data version against pruning (rule 4).
CREATE TABLE scenario (
    id           text PRIMARY KEY,
    data_version text NOT NULL REFERENCES data_version(id),
    saved        boolean NOT NULL DEFAULT false,
    body         jsonb   NOT NULL DEFAULT '{}'::jsonb,
    created_at   timestamptz NOT NULL DEFAULT now()
);

-- Long work (core/api/conventions rule 5).
CREATE TABLE job (
    id           text PRIMARY KEY,
    process      text NOT NULL,
    status       text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'done', 'failed')),
    progress     double precision NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 1),
    data_version text,
    inputs       jsonb NOT NULL DEFAULT '{}'::jsonb,
    result       jsonb,
    error        jsonb,                     -- {code, message_key, params}
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX job_queue_idx ON job (status, created_at);
