-- Keep samples and calibration history even after a road version is archived.
CREATE TABLE validation_sample (
    data_version text PRIMARY KEY,
    trips jsonb NOT NULL
);
CREATE TABLE validation_usage (
    month date PRIMARY KEY,
    attempts integer NOT NULL
);
CREATE TABLE calibration_run (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT now(),
    data_version text NOT NULL,
    parameters jsonb NOT NULL,
    fit_error double precision NOT NULL,
    check_error double precision NOT NULL,
    previous_error double precision NOT NULL,
    kept boolean NOT NULL
);
