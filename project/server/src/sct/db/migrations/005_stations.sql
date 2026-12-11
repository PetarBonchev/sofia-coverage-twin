-- Stations per data version and the OSM check (core/data/stations).
CREATE TABLE data.station (
    data_version text NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    id           text NOT NULL,
    service      text NOT NULL CHECK (service IN ('ambulance', 'fire')),
    name         text NOT NULL,
    address      text,
    crews_total  integer NOT NULL CHECK (crews_total >= 0),
    geom         geometry(Point, 4326) NOT NULL,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id),
    PRIMARY KEY (data_version, id)
);

-- Differences between the repo list and OSM (rule 4): reported, never applied.
CREATE TABLE data.station_check (
    data_version text NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    kind         text NOT NULL CHECK (kind IN ('matched', 'list_only', 'osm_only')),
    service      text NOT NULL,
    station_id   text,                      -- repo id (matched, list_only)
    osm_id       text,                      -- n123 / w123 / r123 (matched, osm_only)
    osm_name     text,
    distance_m   double precision,          -- matched only
    geom         geometry(Point, 4326) NOT NULL,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id)
);
