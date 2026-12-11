-- Result cache (core/stack rule 7): one result per process, scenario and data version.
CREATE TABLE result_cache (
    key          text PRIMARY KEY,          -- sha256 of process + scenario + data version
    process      text NOT NULL,
    data_version text NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    result       jsonb NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now()
);
