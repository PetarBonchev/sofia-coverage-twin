-- data-sync/data rule 2: a version is used only once everything in it is loaded.
ALTER TABLE data_version ADD COLUMN ready boolean NOT NULL DEFAULT true;

-- The tile functions fall back to the newest version: the newest that is ready.
DO $$
DECLARE f oid;
BEGIN
    FOR f IN SELECT oid FROM pg_proc WHERE pronamespace = 'public'::regnamespace
             AND prosrc LIKE '%(SELECT max(id) FROM data_version)%' LOOP
        EXECUTE replace(pg_get_functiondef(f), '(SELECT max(id) FROM data_version)',
                        '(SELECT max(id) FROM data_version WHERE ready)');
    END LOOP;
END $$;

-- core/stack, Interactive queue: a job whose worker stopped is queued again once.
ALTER TABLE job ADD COLUMN attempts integer NOT NULL DEFAULT 0;
