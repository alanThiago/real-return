CREATE SCHEMA IF NOT EXISTS bronze;

CREATE TABLE IF NOT EXISTS bronze.api_responses (
    source text NOT NULL,
    window_start timestamptz NOT NULL,
    window_end timestamptz NOT NULL,
    payload jsonb NOT NULL,
    origin text NOT NULL,
    run_id text NOT NULL,
    ingested_at timestamptz NOT NULL,
    PRIMARY KEY (source, window_start),
    CHECK (origin IN ('api', 'sample')),
    CHECK (window_end > window_start)
);
