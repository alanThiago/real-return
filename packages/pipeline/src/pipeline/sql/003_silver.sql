CREATE SCHEMA IF NOT EXISTS silver;

CREATE TABLE IF NOT EXISTS silver.candles (
    symbol text NOT NULL,
    open_time timestamptz NOT NULL,
    close_time timestamptz NOT NULL,
    open numeric(20,8) NOT NULL,
    high numeric(20,8) NOT NULL,
    low numeric(20,8) NOT NULL,
    close numeric(20,8) NOT NULL,
    volume numeric(28,8) NOT NULL,
    quote_volume numeric(28,8) NOT NULL,
    trade_count integer NOT NULL,
    reference_date date NOT NULL,
    origin text NOT NULL,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (symbol, open_time),
    CHECK (open > 0),
    CHECK (high > 0),
    CHECK (low > 0),
    CHECK (close > 0),
    CHECK (high >= low),
    CHECK (volume >= 0),
    CHECK (close_time > open_time),
    CHECK (origin IN ('api', 'sample'))
);

CREATE INDEX IF NOT EXISTS candles_reference_date_idx
    ON silver.candles (reference_date);
CREATE INDEX IF NOT EXISTS candles_updated_at_idx
    ON silver.candles (updated_at);

CREATE TABLE IF NOT EXISTS silver.usd_brl (
    quote_date date NOT NULL,
    rate numeric(10,4) NOT NULL,
    origin text NOT NULL,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (quote_date),
    CHECK (rate > 0),
    CHECK (origin IN ('api', 'sample'))
);

CREATE INDEX IF NOT EXISTS usd_brl_updated_at_idx
    ON silver.usd_brl (updated_at);
