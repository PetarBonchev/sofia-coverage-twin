-- Road network per data version (core/data/road-network).
CREATE TABLE data.road_node (
    data_version text   NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    id           bigint NOT NULL,           -- OSM node id
    node_type    text   NOT NULL CHECK (node_type IN ('traffic_signals', 'roundabout', 'crossing', 'intersection', 'none')),
    geom         geometry(Point, 4326) NOT NULL,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id),
    PRIMARY KEY (data_version, id)
);

CREATE TABLE data.road_segment (
    data_version    text    NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    id              bigint  NOT NULL,
    from_node       bigint  NOT NULL,
    to_node         bigint  NOT NULL,
    length_m        double precision NOT NULL,
    road_type       text    NOT NULL,
    speed_limit_kmh double precision,
    contraflow      boolean NOT NULL,
    osm_way         bigint  NOT NULL,
    geom            geometry(LineString, 4326) NOT NULL,
    fetch_id        bigint  NOT NULL REFERENCES source_fetch(id),
    PRIMARY KEY (data_version, id)
);
CREATE INDEX road_segment_geom_idx ON data.road_segment USING gist (geom);
