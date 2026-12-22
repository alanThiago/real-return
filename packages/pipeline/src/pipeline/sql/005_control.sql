CREATE SCHEMA IF NOT EXISTS control;

CREATE TABLE IF NOT EXISTS control.gold_watermark (
    pipeline text NOT NULL,
    watermark timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (pipeline)
);
