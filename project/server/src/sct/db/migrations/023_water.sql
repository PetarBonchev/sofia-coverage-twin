-- Parks and grass for the base map (core/view/map rule 1): tile source `parks`.
CREATE OR REPLACE FUNCTION public.parks(z integer, x integer, y integer, query_params json DEFAULT '{}'::json)
RETURNS bytea AS $$
    SELECT ST_AsMVT(t, 'parks', 4096, 'geom') FROM (
        SELECT l.osm_id, l.kind,
               ST_AsMVTGeom(ST_Transform(l.geom, 3857), ST_TileEnvelope(z, x, y), 4096, 64, true) AS geom
        FROM data.landuse l
        WHERE l.kind IN ('green','water')
          AND l.data_version = coalesce(query_params->>'data_version', (SELECT max(id) FROM data_version))
          AND l.geom && ST_Transform(ST_TileEnvelope(z, x, y, margin => 0.02), 4326)
    ) t WHERE t.geom IS NOT NULL
$$ LANGUAGE sql STABLE PARALLEL SAFE;
