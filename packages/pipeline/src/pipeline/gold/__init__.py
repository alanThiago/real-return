from datetime import date, datetime
from typing import Any

import pandas as pd
from airflow.providers.postgres.hooks.postgres import PostgresHook
from core.tables import CONTROL_GOLD_WATERMARK, SILVER_CANDLES, SILVER_USD_BRL

from pipeline.db import REALRETURN_DB_CONNECTION_ID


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
