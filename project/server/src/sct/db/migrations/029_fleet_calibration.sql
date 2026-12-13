CREATE TABLE fleet_calibration (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 data_version text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 parameters jsonb NOT NULL,
 baseline double precision NOT NULL,
 score double precision NOT NULL,
 kept boolean NOT NULL,
 report jsonb NOT NULL
);
