CREATE TABLE model_settings (
  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
  overrides jsonb NOT NULL DEFAULT '{}',
  revision bigint NOT NULL DEFAULT 0
);
INSERT INTO model_settings DEFAULT VALUES;
CREATE TABLE data.hospital (
  data_version text REFERENCES data_version(id) ON DELETE CASCADE,
  id text, name text NOT NULL, emergency boolean NOT NULL,
  transports integer, share double precision, source text NOT NULL,
  geom geometry(Point,4326) NOT NULL, fetch_id bigint NOT NULL REFERENCES source_fetch(id), PRIMARY KEY(data_version,id)
);
CREATE TABLE data.hospital_check (
  data_version text REFERENCES data_version(id) ON DELETE CASCADE,
  detail jsonb NOT NULL, fetch_id bigint NOT NULL REFERENCES source_fetch(id)
);
