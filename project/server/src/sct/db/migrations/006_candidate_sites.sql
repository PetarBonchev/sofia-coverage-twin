-- Candidate sites (candidate-sites/data).
CREATE TABLE data.candidate_exclusion (
    data_version text NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    osm_id       text NOT NULL,
    geom         geometry(MultiPolygon, 4326) NOT NULL,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id)
);
CREATE INDEX candidate_exclusion_geom_idx ON data.candidate_exclusion USING gist (geom);

CREATE TABLE data.ideal_point (
    data_version text   NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    id           bigint NOT NULL,
    geom         geometry(Point, 4326) NOT NULL,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id),
    PRIMARY KEY (data_version, id)
);

CREATE TABLE data.real_spot (
    data_version text NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    id           text NOT NULL,             -- OSM id, building id or station:<id>
    kind         text NOT NULL CHECK (kind IN ('parking', 'free_land', 'building', 'station', 'hospital')),
    area_m2      double precision,
    geom         geometry(Point, 4326) NOT NULL,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id),
    PRIMARY KEY (data_version, id)
);
CREATE INDEX real_spot_geom_idx ON data.real_spot USING gist (geom);

-- The user's own edits (rule 3 `user`, rule 5): kept across data versions.
CREATE TABLE spot_edit (
    id         bigserial PRIMARY KEY,
    action     text NOT NULL CHECK (action IN ('add', 'remove')),
    spot_id    text,                        -- for remove: the spot's id
    area_m2    double precision,            -- for add
    geom       geometry(Point, 4326),       -- for add
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((action = 'add' AND geom IS NOT NULL) OR (action = 'remove' AND spot_id IS NOT NULL))
);
