CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE IF NOT EXISTS audit.pipeline_runs (
    dag_id text NOT NULL,
    run_id text NOT NULL,
    task_id text NOT NULL,
    try_number smallint NOT NULL,
    source text,
    window_start timestamptz,
    window_end timestamptz,
    status text NOT NULL,
    origin text,
    rows_read integer,
    rows_written integer,
    rows_rejected integer,
    error_message text,
    started_at timestamptz NOT NULL,
    finished_at timestamptz NOT NULL,
    PRIMARY KEY (dag_id, run_id, task_id, try_number),
    CHECK (status IN ('success', 'retry', 'failed'))
);

CREATE INDEX IF NOT EXISTS pipeline_runs_finished_at_idx
    ON audit.pipeline_runs (finished_at);
CREATE INDEX IF NOT EXISTS pipeline_runs_source_finished_at_idx
    ON audit.pipeline_runs (source, finished_at);
