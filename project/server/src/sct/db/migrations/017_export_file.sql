-- Files made by export jobs (export/logic), served at /api/v1/jobs/{id}/file.
CREATE TABLE export_file (
    job_id       text PRIMARY KEY REFERENCES job(id) ON DELETE CASCADE,
    filename     text NOT NULL,
    content_type text NOT NULL,
    data         bytea NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now()
);
