CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE IF NOT EXISTS gold.hourly_metrics (
    symbol text NOT NULL,
    open_time timestamptz NOT NULL,
    reference_date date NOT NULL,
    close_usd numeric(20,8) NOT NULL,
    usd_brl_rate numeric(10,4) NOT NULL,
    usd_brl_quote_date date NOT NULL,
    close_brl numeric(24,8) NOT NULL,
    sma_20 double precision,
    sma_50 double precision,
    rsi_14 double precision,
    bb_upper double precision,
    bb_lower double precision,
    origin text NOT NULL,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (symbol, open_time),
    CHECK (origin IN ('api', 'sample'))
);

CREATE INDEX IF NOT EXISTS hourly_metrics_reference_date_idx
    ON gold.hourly_metrics (reference_date);

CREATE TABLE IF NOT EXISTS gold.daily_returns (
    symbol text NOT NULL,
    reference_date date NOT NULL,
    close_usd numeric(20,8) NOT NULL,
    usd_brl_rate numeric(10,4) NOT NULL,
    usd_brl_quote_date date NOT NULL,
    close_brl numeric(24,8) NOT NULL,
    log_return_btc double precision,
    log_return_fx double precision,
    log_return_brl double precision,
    is_complete boolean NOT NULL,
    origin text NOT NULL,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (symbol, reference_date),
    CHECK (origin IN ('api', 'sample'))
);

CREATE TABLE IF NOT EXISTS gold.alerts (
    alert_type text NOT NULL,
    symbol text NOT NULL,
    reference_time timestamptz NOT NULL,
    observed_value double precision NOT NULL,
    threshold double precision NOT NULL,
    message text NOT NULL,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (alert_type, symbol, reference_time)
);
