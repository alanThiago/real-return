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
        to_date(item ->> 'data', 'DD/MM/YYYY') AS quote_date,
        (item ->> 'valor')::numeric(10,4) AS rate,
        origin,
        ingested_at
    FROM expanded
),
deduplicated AS (
    SELECT DISTINCT ON (quote_date)
        quote_date,
        rate,
        origin
    FROM typed
    ORDER BY quote_date, ingested_at DESC
),
written AS (
    INSERT INTO silver.usd_brl (
        quote_date,
        rate,
        origin,
        updated_at
    )
    SELECT quote_date, rate, origin, now()
    FROM deduplicated
    ON CONFLICT (quote_date) DO UPDATE SET
        rate = EXCLUDED.rate,
        origin = EXCLUDED.origin,
        updated_at = now()
    WHERE (silver.usd_brl.rate, silver.usd_brl.origin)
        IS DISTINCT FROM (EXCLUDED.rate, EXCLUDED.origin)
    RETURNING 1
)
SELECT
    (SELECT count(*) FROM expanded) AS rows_read,
    0 AS rows_rejected,
    (SELECT count(*) FROM written) AS rows_written;
