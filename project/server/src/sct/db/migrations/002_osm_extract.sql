-- The OSM extract of each data version, cut to Sofia Municipality (P1-01).
CREATE TABLE data.osm_extract (
    data_version text   PRIMARY KEY REFERENCES data_version(id) ON DELETE CASCADE,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id),
    path         text   NOT NULL,           -- the cut .osm.pbf on the data volume
    bytes        bigint NOT NULL,
    osm_timestamp timestamptz,              -- replication time of the extract
    boundary     geometry(MultiPolygon, 4326) NOT NULL
);
