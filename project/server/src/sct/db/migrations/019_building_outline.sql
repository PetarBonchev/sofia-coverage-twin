-- Building footprints and the OSM `height` tag for the map (core/view/map rules 1-2).
-- The centre point (`geom`) stays what every computation uses (core/data/buildings).
ALTER TABLE data.building ADD COLUMN outline geometry(MultiPolygon, 4326);
ALTER TABLE data.building ADD COLUMN height_m double precision;

CREATE OR REPLACE FUNCTION public.buildings(z integer, x integer, y integer, query_params json DEFAULT '{}'::json)
RETURNS bytea AS $$
    SELECT ST_AsMVT(t, 'buildings', 4096, 'geom') FROM (
        SELECT b.id, b.building_type, b.levels, b.height_m, b.footprint_m2,
               ST_AsMVTGeom(ST_Transform(coalesce(b.outline, b.geom), 3857), ST_TileEnvelope(z, x, y), 4096, 64, true) AS geom
        FROM data.building b
        WHERE b.data_version = coalesce(query_params->>'data_version', (SELECT max(id) FROM data_version))
          AND coalesce(b.outline, b.geom) && ST_Transform(ST_TileEnvelope(z, x, y, margin => 0.02), 4326)
    ) t WHERE t.geom IS NOT NULL
$$ LANGUAGE sql STABLE PARALLEL SAFE;
