-- Trees for the 3D view (core/view/map rule 2) and their tile source `trees`:
-- each tree is a trunk block and a crown block on top of it (part = trunk | crown),
-- with the heights the client extrudes them to.
CREATE TABLE data.tree (
    data_version text NOT NULL REFERENCES data_version(id) ON DELETE CASCADE,
    osm_id       text NOT NULL,
    geom         geometry(Point, 4326) NOT NULL,
    fetch_id     bigint NOT NULL REFERENCES source_fetch(id)
);
CREATE INDEX tree_geom_idx ON data.tree USING gist (geom);
CREATE INDEX tree_version_idx ON data.tree (data_version);

CREATE FUNCTION public.trees(z integer, x integer, y integer, query_params json DEFAULT '{}'::json)
RETURNS bytea AS $$
    SELECT ST_AsMVT(t, 'trees', 4096, 'geom') FROM (
        SELECT p.part, p.base_m, p.top_m,
               ST_AsMVTGeom(ST_Transform(ST_Buffer(tr.geom::geography, p.radius_m, 'quad_segs=3')::geometry, 3857),
                            ST_TileEnvelope(z, x, y), 4096, 64, true) AS geom
        FROM data.tree tr
        CROSS JOIN (VALUES ('trunk', 0.0, 2.2, 0.35), ('crown', 2.2, 6.5, 2.4)) AS p(part, base_m, top_m, radius_m)
        WHERE z >= 14
          AND tr.data_version = coalesce(query_params->>'data_version', (SELECT max(id) FROM data_version))
          AND tr.geom && ST_Transform(ST_TileEnvelope(z, x, y, margin => 0.02), 4326)
    ) t WHERE t.geom IS NOT NULL
$$ LANGUAGE sql STABLE PARALLEL SAFE;
