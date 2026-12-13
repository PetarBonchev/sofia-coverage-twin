-- Lighter street tiles far out (core/view/map): at zoom 12 and below a tile held every segment of the city with
-- full detail (2.4 MB gzipped at zoom 10). There the lines are simplified to one tile unit (a pixel or less) and
-- the end nodes, needed only to pick a street up close, are left out. Every segment keeps its id, so street
-- colours (feature state) are unchanged. Two queries, as a column of NULLs would still write its key.
CREATE OR REPLACE FUNCTION public.streets(z integer, x integer, y integer, query_params json DEFAULT '{}'::json)
RETURNS bytea AS $$
DECLARE
    v text := coalesce(query_params->>'data_version', (SELECT max(id) FROM data_version));
    env geometry := ST_TileEnvelope(z, x, y);
    box geometry := ST_Transform(ST_TileEnvelope(z, x, y, margin => 0.02), 4326);
    out bytea;
BEGIN
    IF z > 12 THEN
        SELECT ST_AsMVT(t, 'streets', 4096, 'geom', 'id') INTO out FROM (
            SELECT s.id, s.road_type, s.from_node, s.to_node,
                   ST_AsMVTGeom(ST_Transform(s.geom, 3857), env, 4096, 64, true) AS geom
            FROM data.road_segment s
            WHERE s.data_version = v AND s.geom && box
        ) t WHERE t.geom IS NOT NULL;
    ELSE
        SELECT ST_AsMVT(t, 'streets', 4096, 'geom', 'id') INTO out FROM (
            SELECT s.id, s.road_type,
                   ST_AsMVTGeom(ST_Simplify(ST_Transform(s.geom, 3857), 40075016.686 / (2 ^ z) / 4096), env, 4096, 64, true) AS geom
            FROM data.road_segment s
            WHERE s.data_version = v AND s.geom && box
        ) t WHERE t.geom IS NOT NULL;
    END IF;
    RETURN out;
END
$$ LANGUAGE plpgsql STABLE PARALLEL SAFE;
