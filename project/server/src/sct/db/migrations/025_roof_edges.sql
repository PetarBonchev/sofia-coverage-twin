-- Keep the existing building layer. Add a narrow roof rim at 3D zooms.
CREATE INDEX building_tile_bounds ON data.building USING gist (coalesce(outline, geom));

CREATE OR REPLACE FUNCTION public.buildings(z integer, x integer, y integer, query_params json DEFAULT '{}'::json)
RETURNS bytea AS $$
    WITH visible AS MATERIALIZED (
        SELECT b.id, b.building_type, b.levels, b.height_m, b.footprint_m2,
               ST_Transform(coalesce(b.outline, b.geom), 3857) AS shape
        FROM data.building b
        WHERE b.data_version = coalesce(query_params->>'data_version', (SELECT max(id) FROM data_version))
          AND coalesce(b.outline, b.geom) && ST_Transform(ST_TileEnvelope(z, x, y, margin => 0.02), 4326)
    ), blocks AS (
        SELECT id, building_type, levels, height_m, footprint_m2,
               ST_AsMVTGeom(shape, ST_TileEnvelope(z, x, y), 4096, 64, true) AS geom FROM visible
    ), rims AS (
        SELECT levels, height_m, ST_AsMVTGeom(
            ST_Buffer(ST_Boundary(shape), 0.65, 'join=mitre'), ST_TileEnvelope(z, x, y), 4096, 64, true) AS geom
        FROM visible WHERE z >= 15 AND ST_Dimension(shape) = 2
    )
    SELECT (SELECT ST_AsMVT(blocks, 'buildings', 4096, 'geom') FROM blocks WHERE geom IS NOT NULL)
        || (SELECT ST_AsMVT(rims, 'rims', 4096, 'geom') FROM rims WHERE geom IS NOT NULL)
$$ LANGUAGE sql STABLE PARALLEL SAFE;
