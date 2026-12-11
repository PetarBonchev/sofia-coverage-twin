-- Population points (core/data/population). GHS-POP and ENACT-POP are
-- once-only sources; the points of a population fetch are scaled with the
-- districts fetch named here.
CREATE TABLE data.population_point (
    fetch_id          bigint NOT NULL REFERENCES source_fetch(id),
    id                integer NOT NULL,
    district          integer NOT NULL,
    districts_fetch   bigint NOT NULL REFERENCES source_fetch(id),
    ghs_value         double precision NOT NULL,
    residents         double precision NOT NULL,     -- scaled to the NSI total (rule 2)
    day_ratio         real[] NOT NULL,               -- 12 months (rules 3-4)
    geom              geometry(Point, 4326) NOT NULL,
    PRIMARY KEY (fetch_id, id)
);
CREATE INDEX population_point_geom_idx ON data.population_point USING gist (geom);

CREATE VIEW version_population_point AS
SELECT vf.data_version, p.* FROM data_version_fetch vf
JOIN data.population_point p ON p.fetch_id = vf.fetch_id
WHERE vf.source = 'population';
