WITH bronze_rows AS (
    SELECT response.payload, response.origin, response.ingested_at
    FROM bronze.api_responses AS response
    WHERE response.source = %(source)s
      AND response.window_start = ANY(%(window_starts)s::timestamptz[])
),
expanded AS (
    SELECT item, origin, ingested_at
    FROM bronze_rows
    CROSS JOIN LATERAL jsonb_array_elements(payload) AS item
),
typed AS (
    SELECT
        %(symbol)s::text AS symbol,
        to_timestamp((item ->> 0)::numeric / 1000) AS open_time,
        to_timestamp((item ->> 6)::numeric / 1000) AS close_time,
        (item ->> 1)::numeric(20,8) AS open,
        (item ->> 2)::numeric(20,8) AS high,
        (item ->> 3)::numeric(20,8) AS low,
        (item ->> 4)::numeric(20,8) AS close,
        (item ->> 5)::numeric(28,8) AS volume,
        (item ->> 7)::numeric(28,8) AS quote_volume,
        (item ->> 8)::integer AS trade_count,
        origin,
        ingested_at
    FROM expanded
),
closed AS (
    SELECT DISTINCT ON (open_time)
        symbol,
        open_time,
        close_time,
        open,
        high,
        low,
        close,
        volume,
        quote_volume,
        trade_count,
        (open_time AT TIME ZONE 'America/Sao_Paulo')::date AS reference_date,
        origin
    FROM typed
    WHERE close_time < %(window_end)s::timestamptz
    ORDER BY open_time, ingested_at DESC
),
written AS (
    INSERT INTO silver.candles (
        symbol,
        open_time,
        close_time,
        open,
        high,
        low,
        close,
        volume,
        quote_volume,
        trade_count,
        reference_date,
        origin,
        updated_at
    )
    SELECT
        symbol,
        open_time,
        close_time,
        open,
        high,
        low,
        close,
        volume,
        quote_volume,
        trade_count,
        reference_date,
        origin,
        now()
    FROM closed
    ON CONFLICT (symbol, open_time) DO UPDATE SET
        close_time = EXCLUDED.close_time,
        open = EXCLUDED.open,
        high = EXCLUDED.high,
        low = EXCLUDED.low,
        close = EXCLUDED.close,
        volume = EXCLUDED.volume,
        quote_volume = EXCLUDED.quote_volume,
        trade_count = EXCLUDED.trade_count,
        reference_date = EXCLUDED.reference_date,
        origin = EXCLUDED.origin,
        updated_at = now()
    WHERE (
        silver.candles.close_time,
        silver.candles.open,
        silver.candles.high,
        silver.candles.low,
        silver.candles.close,
        silver.candles.volume,
        silver.candles.quote_volume,
        silver.candles.trade_count,
        silver.candles.reference_date,
        silver.candles.origin
    ) IS DISTINCT FROM (
        EXCLUDED.close_time,
        EXCLUDED.open,
        EXCLUDED.high,
        EXCLUDED.low,
        EXCLUDED.close,
        EXCLUDED.volume,
        EXCLUDED.quote_volume,
        EXCLUDED.trade_count,
        EXCLUDED.reference_date,
        EXCLUDED.origin
    )
    RETURNING 1
)
SELECT
    (SELECT count(*) FROM expanded) AS rows_read,
    (SELECT count(*) FROM typed WHERE close_time >= %(window_end)s::timestamptz)
        AS rows_rejected,
    (SELECT count(*) FROM written) AS rows_written;
