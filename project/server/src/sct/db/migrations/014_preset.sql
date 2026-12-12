-- future-district/data: the preset of each type, chosen per data version.
-- content: roads, gates, buildings and population points in metres
-- (EPSG:32634) relative to the centre of the copied square.
CREATE TABLE data.preset (
    data_version  text NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    type          text NOT NULL,
    residents     double precision NOT NULL,
    buildings     integer NOT NULL,
    area_m2       double precision NOT NULL,
    source_centre geometry(Point, 4326) NOT NULL,
    content       jsonb NOT NULL,
    fetch_id      bigint NOT NULL REFERENCES source_fetch(id),   -- the OSM fetch of the version
    PRIMARY KEY (data_version, type)
);
