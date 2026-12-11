-- Base crews set in Settings (core/data/stations rule 3): overrides the repo list's crews_total.
CREATE TABLE station_crews (
    station_id  text PRIMARY KEY,
    crews_total integer NOT NULL CHECK (crews_total BETWEEN 0 AND 50),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
