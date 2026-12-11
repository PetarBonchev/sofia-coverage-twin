-- Buildings per data version (core/data/buildings) and districts
-- (core/data/districts). Districts are a once-only source: their rows belong
-- to a fetch, and a data version uses the districts fetch it holds.
CREATE TABLE data.district (
    fetch_id       bigint NOT NULL REFERENCES source_fetch(id),
    id             integer NOT NULL,
    name_bg        text NOT NULL,
    name_en        text NOT NULL,
    residents_2021 integer NOT NULL,
    geom           geometry(MultiPolygon, 4326) NOT NULL,
    PRIMARY KEY (fetch_id, id)
);
CREATE INDEX district_geom_idx ON data.district USING gist (geom);

-- The districts of a data version.
CREATE VIEW version_district AS
SELECT vf.data_version, d.* FROM data_version_fetch vf
JOIN data.district d ON d.fetch_id = vf.fetch_id
WHERE vf.source = 'districts';

CREATE TABLE data.building (
    data_version  text   NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    id            text   NOT NULL,          -- w<way id> or r<relation id>
    building_type text   NOT NULL,          -- OSM `building` value
    levels        double precision,         -- OSM building:levels, if set
    start_date    text,                     -- OSM start_date, if set
    footprint_m2  double precision NOT NULL,
    district      integer,                  -- set once districts are loaded
    geom          geometry(Point, 4326) NOT NULL,
    fetch_id      bigint NOT NULL REFERENCES source_fetch(id),
    PRIMARY KEY (data_version, id)
);
CREATE INDEX building_geom_idx ON data.building USING gist (geom);
