from bisect import bisect_right
from datetime import date, datetime
from decimal import Decimal
import logging
from typing import Any

import pandas as pd
from airflow.providers.postgres.hooks.postgres import PostgresHook
from core.tables import CONTROL_GOLD_WATERMARK, SILVER_CANDLES, SILVER_USD_BRL

from pipeline.db import REALRETURN_DB_CONNECTION_ID


logger = logging.getLogger(__name__)
HOURLY_COLUMNS = [
    "symbol",
    "open_time",
    "reference_date",
    "close_usd",
    "usd_brl_rate",
    "usd_brl_quote_date",
    "close_brl",
    "sma_20",
    "sma_50",
    "rsi_14",
    "bb_upper",
    "bb_lower",
    "origin",
]


def earliest_changed_date(
    candles: pd.DataFrame,
    usd_brl: pd.DataFrame,
    watermark: datetime | None,
) -> date | None:
    """Return the oldest Silver date changed after the successful watermark."""
    dates: list[date] = []
    for frame, date_column in (
        (candles, "reference_date"),
        (usd_brl, "quote_date"),
    ):
        changed = frame
        if watermark is not None and not frame.empty:
            changed = frame.loc[frame["updated_at"] > watermark]
        if not changed.empty:
            dates.append(changed[date_column].min())
    return min(dates) if dates else None


def plan_recompute() -> dict[str, Any]:
    """Read the database clock, watermark and Silver changes for a Gold run."""
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT now()")
        run_started_at = cursor.fetchone()[0]
        cursor.execute(
            f"SELECT watermark FROM {CONTROL_GOLD_WATERMARK} "
            "WHERE pipeline = 'gold'"
        )
        row = cursor.fetchone()
        watermark = row[0] if row else None
        cursor.execute(
            f"SELECT reference_date, updated_at FROM {SILVER_CANDLES}"
        )
        candles = pd.DataFrame(
            cursor.fetchall(), columns=["reference_date", "updated_at"]
        )
        cursor.execute(f"SELECT quote_date, updated_at FROM {SILVER_USD_BRL}")
        usd_brl = pd.DataFrame(
            cursor.fetchall(), columns=["quote_date", "updated_at"]
        )

    recompute_from = earliest_changed_date(candles, usd_brl, watermark)
    return {
        "run_started_at": run_started_at.isoformat(),
        "recompute_from": recompute_from.isoformat() if recompute_from else None,
        "has_changes": recompute_from is not None,
        "rows_read": len(candles) + len(usd_brl),
    }


def build_hourly_metrics(
    candles: pd.DataFrame,
    usd_brl: pd.DataFrame,
    recompute_from: date,
) -> tuple[pd.DataFrame, int]:
    """Convert candles to BRL using the last quote available on each date."""
    quotes = usd_brl.sort_values("quote_date").to_dict("records")
    quote_dates = [quote["quote_date"] for quote in quotes]
    rows: list[dict[str, Any]] = []
    rejected = 0

    for candle in candles.sort_values("open_time").to_dict("records"):
        quote_index = bisect_right(quote_dates, candle["reference_date"]) - 1
        if quote_index < 0:
            if candle["reference_date"] >= recompute_from:
                rejected += 1
                logger.warning(
                    "Rejecting candle %s: no USD/BRL quote on or before %s",
                    candle["open_time"],
                    candle["reference_date"],
                )
            continue
        if candle["reference_date"] < recompute_from:
            continue

        quote = quotes[quote_index]
        close_usd = candle["close"]
        usd_brl_rate = quote["rate"]
        if not isinstance(close_usd, Decimal) or not isinstance(
            usd_brl_rate, Decimal
        ):
            raise TypeError("Money values must be Decimal")
        rows.append(
            {
                "symbol": candle["symbol"],
                "open_time": candle["open_time"],
                "reference_date": candle["reference_date"],
                "close_usd": close_usd,
                "usd_brl_rate": usd_brl_rate,
                "usd_brl_quote_date": quote["quote_date"],
                "close_brl": close_usd * usd_brl_rate,
                "sma_20": None,
                "sma_50": None,
                "rsi_14": None,
                "bb_upper": None,
                "bb_lower": None,
                "origin": (
                    "sample"
                    if "sample" in (candle["origin"], quote["origin"])
                    else "api"
                ),
            }
        )
    return pd.DataFrame(rows, columns=HOURLY_COLUMNS), rejected


def read_hourly_inputs(recompute_from: date) -> tuple[pd.DataFrame, pd.DataFrame]:
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.execute(
            f"""
            WITH warmup AS (
                SELECT symbol, open_time, reference_date, close, origin
                FROM {SILVER_CANDLES}
                WHERE open_time < (%s::date::timestamp AT TIME ZONE 'America/Sao_Paulo')
                ORDER BY open_time DESC
                LIMIT 100
            ), changed_and_later AS (
                SELECT symbol, open_time, reference_date, close, origin
                FROM {SILVER_CANDLES}
                WHERE open_time >= (%s::date::timestamp AT TIME ZONE 'America/Sao_Paulo')
            )
            SELECT * FROM warmup
            UNION ALL
            SELECT * FROM changed_and_later
            ORDER BY open_time
            """,
            (recompute_from, recompute_from),
        )
        candles = pd.DataFrame(
            cursor.fetchall(),
            columns=["symbol", "open_time", "reference_date", "close", "origin"],
        )
        cursor.execute(
            f"SELECT quote_date, rate, origin FROM {SILVER_USD_BRL} "
            "ORDER BY quote_date"
        )
        usd_brl = pd.DataFrame(
            cursor.fetchall(), columns=["quote_date", "rate", "origin"]
        )
    return candles, usd_brl


def write_hourly_metrics(metrics: pd.DataFrame) -> int:
    if metrics.empty:
        return 0
    statement = """
        INSERT INTO gold.hourly_metrics (
            symbol, open_time, reference_date, close_usd, usd_brl_rate,
            usd_brl_quote_date, close_brl, sma_20, sma_50, rsi_14,
            bb_upper, bb_lower, origin, updated_at
        ) VALUES (
            %(symbol)s, %(open_time)s, %(reference_date)s, %(close_usd)s,
            %(usd_brl_rate)s, %(usd_brl_quote_date)s, %(close_brl)s,
            %(sma_20)s, %(sma_50)s, %(rsi_14)s, %(bb_upper)s, %(bb_lower)s,
            %(origin)s, now()
        )
        ON CONFLICT (symbol, open_time) DO UPDATE SET
            reference_date = EXCLUDED.reference_date,
            close_usd = EXCLUDED.close_usd,
            usd_brl_rate = EXCLUDED.usd_brl_rate,
            usd_brl_quote_date = EXCLUDED.usd_brl_quote_date,
            close_brl = EXCLUDED.close_brl,
            sma_20 = EXCLUDED.sma_20,
            sma_50 = EXCLUDED.sma_50,
            rsi_14 = EXCLUDED.rsi_14,
            bb_upper = EXCLUDED.bb_upper,
            bb_lower = EXCLUDED.bb_lower,
            origin = EXCLUDED.origin,
            updated_at = now()
        WHERE (
            gold.hourly_metrics.reference_date,
            gold.hourly_metrics.close_usd,
            gold.hourly_metrics.usd_brl_rate,
            gold.hourly_metrics.usd_brl_quote_date,
            gold.hourly_metrics.close_brl,
            gold.hourly_metrics.sma_20,
            gold.hourly_metrics.sma_50,
            gold.hourly_metrics.rsi_14,
            gold.hourly_metrics.bb_upper,
            gold.hourly_metrics.bb_lower,
            gold.hourly_metrics.origin
        ) IS DISTINCT FROM (
            EXCLUDED.reference_date, EXCLUDED.close_usd,
            EXCLUDED.usd_brl_rate, EXCLUDED.usd_brl_quote_date,
            EXCLUDED.close_brl, EXCLUDED.sma_20, EXCLUDED.sma_50,
            EXCLUDED.rsi_14, EXCLUDED.bb_upper, EXCLUDED.bb_lower,
            EXCLUDED.origin
        )
    """
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.executemany(statement, metrics.to_dict("records"))
        return cursor.rowcount
