-- A tab follows one revision per interactive process. Several tabs can share a job.
CREATE TABLE job_viewer (
    viewer text NOT NULL,
    process text NOT NULL,
    revision bigint NOT NULL,
    job_id text NOT NULL REFERENCES job(id) ON DELETE CASCADE,
    PRIMARY KEY (viewer, process)
);
CREATE INDEX job_viewer_id ON job_viewer(job_id);
ALTER TABLE job ADD COLUMN interactive boolean NOT NULL DEFAULT false;
