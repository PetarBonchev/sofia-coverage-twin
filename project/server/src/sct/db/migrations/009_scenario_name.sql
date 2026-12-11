-- Saved scenarios get a name and short ids (s1, s2, ...).
CREATE SEQUENCE scenario_seq;
ALTER TABLE scenario ADD COLUMN name text;
ALTER TABLE scenario ADD COLUMN is_reference boolean NOT NULL DEFAULT false;
