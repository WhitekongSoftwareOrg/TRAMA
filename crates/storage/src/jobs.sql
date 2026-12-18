CREATE TABLE jobs(
    id TEXT PRIMARY KEY, name TEXT NOT NULL, instructions TEXT NOT NULL,
    directory TEXT NOT NULL, agent TEXT NOT NULL, start TEXT NOT NULL,
    interval_seconds INTEGER, next_run TEXT
);
CREATE TABLE job_attempts(
    job_id TEXT NOT NULL REFERENCES jobs(id), due TEXT NOT NULL,
    started TEXT NOT NULL, finished TEXT, pid INTEGER NOT NULL, process_start TEXT, error TEXT,
    PRIMARY KEY(job_id, due)
);
CREATE UNIQUE INDEX job_active ON job_attempts(job_id)
    WHERE finished IS NULL;
