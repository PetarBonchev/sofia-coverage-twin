-- Vector tiles for the map (core/stack rule 5). Martin publishes these
-- functions from schema public as tile sources `streets` and `buildings`.
-- `?data_version=` picks a version; the default is the newest.
CREATE FUNCTION public.streets(z integer, x integer, y integer, query_params json DEFAULT '{}'::json)
RETURNS bytea AS $$
    SELECT ST_AsMVT(t, 'streets', 4096, 'geom', 'id') FROM (
        SELECT s.id, s.road_type, s.from_node, s.to_node,
               ST_AsMVTGeom(ST_Transform(s.geom, 3857), ST_TileEnvelope(z, x, y), 4096, 64, true) AS geom
        FROM data.road_segment s
        WHERE s.data_version = coalesce(query_params->>'data_version', (SELECT max(id) FROM data_version))
          AND s.geom && ST_Transform(ST_TileEnvelope(z, x, y, margin => 0.02), 4326)
    ) t WHERE t.geom IS NOT NULL
$$ LANGUAGE sql STABLE PARALLEL SAFE;

CREATE FUNCTION public.buildings(z integer, x integer, y integer, query_params json DEFAULT '{}'::json)
RETURNS bytea AS $$
    SELECT ST_AsMVT(t, 'buildings', 4096, 'geom') FROM (
        SELECT b.id, b.building_type, b.levels, b.footprint_m2,
               ST_AsMVTGeom(ST_Transform(b.geom, 3857), ST_TileEnvelope(z, x, y), 4096, 64, true) AS geom
        FROM data.building b
        WHERE b.data_version = coalesce(query_params->>'data_version', (SELECT max(id) FROM data_version))
          AND b.geom && ST_Transform(ST_TileEnvelope(z, x, y, margin => 0.02), 4326)
    ) t WHERE t.geom IS NOT NULL
$$ LANGUAGE sql STABLE PARALLEL SAFE;
