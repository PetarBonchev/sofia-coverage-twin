-- future-district/data (Q7): residential land use, and presets chosen by the fallback.
CREATE TABLE data.landuse (
    data_version text NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    osm_id       text NOT NULL,
    kind         text NOT NULL,
    geom         geometry(MultiPolygon, 4326) NOT NULL,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id)
);
CREATE INDEX landuse_geom_idx ON data.landuse USING gist (geom);

ALTER TABLE data.preset ADD COLUMN approximate boolean NOT NULL DEFAULT false;
