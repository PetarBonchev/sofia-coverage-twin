-- core/data/quality: one row per check of a load.
CREATE TABLE quality_report (
    id           bigserial PRIMARY KEY,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id),
    data_version text REFERENCES data_version(id) ON DELETE SET NULL,
    source       text NOT NULL,
    check_name   text NOT NULL,
    result       text NOT NULL CHECK (result IN ('pass', 'warning', 'fail')),
    numbers      jsonb NOT NULL DEFAULT '{}',
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX quality_report_fetch_idx ON quality_report (fetch_id);
