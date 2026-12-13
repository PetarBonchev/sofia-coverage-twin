-- Fewer streets far out (core/view/map): below zoom 13 service roads (driveways, yards, alleys: 38 % of all
-- segments) are left out of the street tiles. They are under a pixel wide there, yet each one cost the browser
-- work in every layer that draws the tiles. From zoom 13 every street is drawn.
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
            WHERE s.data_version = v AND s.geom && box AND s.road_type <> 'service'
        ) t WHERE t.geom IS NOT NULL;
    END IF;
    RETURN out;
END
$$ LANGUAGE plpgsql STABLE PARALLEL SAFE;
