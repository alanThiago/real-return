from bisect import bisect_right
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import logging
import math
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
from airflow.providers.postgres.hooks.postgres import PostgresHook
from core.tables import CONTROL_GOLD_WATERMARK, SILVER_CANDLES, SILVER_USD_BRL

from pipeline.db import REALRETURN_DB_CONNECTION_ID
from pipeline.settings import get_settings


logger = logging.getLogger(__name__)
SMA_SHORT_WINDOW = 20
SMA_LONG_WINDOW = 50
RSI_PERIOD = 14
RSI_CANDLE_WINDOW = 101
BOLLINGER_STANDARD_DEVIATIONS = 2.0
RSI_OVERBOUGHT_THRESHOLD = 70.0
RSI_OVERSOLD_THRESHOLD = 30.0
USD_BRL_DAILY_MOVE_THRESHOLD = 0.01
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
DAILY_COLUMNS = [
    "symbol",
    "reference_date",
    "close_usd",
    "usd_brl_rate",
    "usd_brl_quote_date",
    "close_brl",
    "log_return_btc",
    "log_return_fx",
    "log_return_brl",
    "is_complete",
    "origin",
]
ALERT_COLUMNS = [
    "alert_type",
    "symbol",
    "reference_time",
    "observed_value",
    "threshold",
    "message",
]


def records_without_nan(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Convert pandas missing scalars to SQL NULL-compatible values."""
    return [
        {
            key: None if pd.isna(value) else value
            for key, value in record.items()
        }
        for record in frame.to_dict("records")
    ]


def wilder_rsi(values: list[float]) -> float | None:
    """Calculate Wilder RSI from at most the last 101 candle closes."""
    window = values[-RSI_CANDLE_WINDOW:]
    if len(window) <= RSI_PERIOD:
        return None

    changes = [current - previous for previous, current in zip(window, window[1:])]
    gains = [max(change, 0.0) for change in changes]
    losses = [max(-change, 0.0) for change in changes]
    average_gain = sum(gains[:RSI_PERIOD]) / RSI_PERIOD
    average_loss = sum(losses[:RSI_PERIOD]) / RSI_PERIOD
    for gain, loss in zip(gains[RSI_PERIOD:], losses[RSI_PERIOD:]):
        average_gain = (
            average_gain * (RSI_PERIOD - 1) + gain
        ) / RSI_PERIOD
        average_loss = (
            average_loss * (RSI_PERIOD - 1) + loss
        ) / RSI_PERIOD

    if average_loss == 0:
        return 50.0 if average_gain == 0 else 100.0
    relative_strength = average_gain / average_loss
    return 100.0 - 100.0 / (1.0 + relative_strength)


def add_technical_indicators(metrics: pd.DataFrame) -> pd.DataFrame:
    """Add deterministic candle-based indicators to hourly metrics."""
    result = metrics.copy()
    if result.empty:
        return result

    result = result.sort_values(["symbol", "open_time"]).reset_index(drop=True)
    for _, indexes in result.groupby("symbol", sort=False).groups.items():
        positions = list(indexes)
        closes = result.loc[positions, "close_usd"].map(float)
        short_rolling = closes.rolling(
            SMA_SHORT_WINDOW, min_periods=SMA_SHORT_WINDOW
        )
        result.loc[positions, "sma_20"] = short_rolling.mean().to_numpy()
        result.loc[positions, "sma_50"] = closes.rolling(
            SMA_LONG_WINDOW, min_periods=SMA_LONG_WINDOW
        ).mean().to_numpy()
        standard_deviation = short_rolling.std(ddof=0)
        result.loc[positions, "bb_upper"] = (
            short_rolling.mean()
            + BOLLINGER_STANDARD_DEVIATIONS * standard_deviation
        ).to_numpy()
        result.loc[positions, "bb_lower"] = (
            short_rolling.mean()
            - BOLLINGER_STANDARD_DEVIATIONS * standard_deviation
        ).to_numpy()
        close_values = closes.tolist()
        result.loc[positions, "rsi_14"] = [
            wilder_rsi(close_values[: position + 1])
            for position in range(len(close_values))
        ]
    return result


def _format_number(value: float, decimal_places: int) -> str:
    formatted = f"{value:,.{decimal_places}f}"
    return formatted.translate(str.maketrans({",": ".", ".": ","}))


def _hourly_alerts(hourly_metrics: pd.DataFrame) -> list[dict[str, Any]]:
    if hourly_metrics.empty:
        return []
    definitions = (
        (
            "rsi_overbought",
            "rsi_14",
            lambda row: row["rsi_14"] > RSI_OVERBOUGHT_THRESHOLD,
            RSI_OVERBOUGHT_THRESHOLD,
            lambda row: "RSI entrou em sobrecompra: "
            + _format_number(row["rsi_14"], 1),
        ),
        (
            "rsi_oversold",
            "rsi_14",
            lambda row: row["rsi_14"] < RSI_OVERSOLD_THRESHOLD,
            RSI_OVERSOLD_THRESHOLD,
            lambda row: "RSI entrou em sobrevenda: "
            + _format_number(row["rsi_14"], 1),
        ),
        (
            "bb_upper_break",
            "bb_upper",
            lambda row: float(row["close_usd"]) > row["bb_upper"],
            None,
            lambda row: "BTC fechou acima da banda superior: US$ "
            + _format_number(float(row["close_usd"]), 2),
        ),
        (
            "bb_lower_break",
            "bb_lower",
            lambda row: float(row["close_usd"]) < row["bb_lower"],
            None,
            lambda row: "BTC fechou abaixo da banda inferior: US$ "
            + _format_number(float(row["close_usd"]), 2),
        ),
    )
    alerts: list[dict[str, Any]] = []
    for _, symbol_rows in hourly_metrics.sort_values(
        ["symbol", "open_time"]
    ).groupby("symbol", sort=False):
        records = symbol_rows.to_dict("records")
        for alert_type, indicator, condition, fixed_threshold, message in definitions:
            previous_matches = False
            for row in records:
                matches = not pd.isna(row[indicator]) and condition(row)
                if matches and not previous_matches:
                    threshold = (
                        fixed_threshold
                        if fixed_threshold is not None
                        else float(row[indicator])
                    )
                    alerts.append(
                        {
                            "alert_type": alert_type,
                            "symbol": row["symbol"],
                            "reference_time": row["open_time"],
                            "observed_value": float(
                                row["rsi_14"]
                                if indicator == "rsi_14"
                                else row["close_usd"]
                            ),
                            "threshold": threshold,
                            "message": message(row),
                        }
                    )
                previous_matches = matches
    return alerts


def _daily_fx_alerts(daily_returns: pd.DataFrame) -> list[dict[str, Any]]:
    if daily_returns.empty:
        return []
    alerts: list[dict[str, Any]] = []
    for _, symbol_rows in daily_returns.sort_values(
        ["symbol", "reference_date"]
    ).groupby("symbol", sort=False):
        previous_quote_date = None
        for row in symbol_rows.to_dict("records"):
            quote_changed = (
                previous_quote_date is not None
                and row["usd_brl_quote_date"] != previous_quote_date
            )
            value = row["log_return_fx"]
            if quote_changed and not pd.isna(value) and abs(value) > USD_BRL_DAILY_MOVE_THRESHOLD:
                direction = "subiu" if value > 0 else "caiu"
                quote_date = row["usd_brl_quote_date"]
                local_midnight = datetime.combine(
                    quote_date,
                    time.min,
                    tzinfo=ZoneInfo("America/Sao_Paulo"),
                ).astimezone(timezone.utc)
                alerts.append(
                    {
                        "alert_type": "usd_brl_daily_move",
                        "symbol": "USDBRL",
                        "reference_time": local_midnight,
                        "observed_value": float(value),
                        "threshold": USD_BRL_DAILY_MOVE_THRESHOLD,
                        "message": (
                            f"Dólar {direction} {_format_number(abs(value) * 100, 2)}% "
                            f"no dia (cotação de {quote_date.strftime('%d/%m/%Y')})"
                        ),
                    }
                )
            previous_quote_date = row["usd_brl_quote_date"]
    return alerts


def build_alerts(
    hourly_metrics: pd.DataFrame,
    daily_returns: pd.DataFrame,
    recompute_from: date,
) -> pd.DataFrame:
    """Build alerts only on condition entry inside the recomputed interval."""
    rows = _hourly_alerts(hourly_metrics) + _daily_fx_alerts(daily_returns)
    start = datetime.combine(
        recompute_from,
        time.min,
        tzinfo=ZoneInfo("America/Sao_Paulo"),
    ).astimezone(timezone.utc)
    rows = [row for row in rows if row["reference_time"] >= start]
    return pd.DataFrame(rows, columns=ALERT_COLUMNS)


def stale_alert_keys(
    current: pd.DataFrame,
    replacement: pd.DataFrame,
    interval_start: datetime,
) -> set[tuple[str, str, datetime]]:
    """Return current alert keys absent from the replacement interval."""
    key_columns = ["alert_type", "symbol", "reference_time"]
    current_keys = {
        tuple(row)
        for row in current.loc[
            current["reference_time"] >= interval_start, key_columns
        ].itertuples(index=False, name=None)
    }
    replacement_keys = {
        tuple(row)
        for row in replacement[key_columns].itertuples(index=False, name=None)
    }
    return current_keys - replacement_keys


def earliest_changed_date(
    candles: pd.DataFrame,
    usd_brl: pd.DataFrame,
    watermark: datetime | None,
    lookback_minutes: int = 0,
) -> date | None:
    """Return the oldest Silver date changed after the successful watermark."""
    cutoff = (
        watermark - timedelta(minutes=lookback_minutes)
        if watermark is not None
        else None
    )
    dates: list[date] = []
    for frame, date_column in (
        (candles, "reference_date"),
        (usd_brl, "quote_date"),
    ):
        changed = frame
        if cutoff is not None and not frame.empty:
            changed = frame.loc[frame["updated_at"] > cutoff]
        if not changed.empty:
            dates.append(changed[date_column].min())
    return min(dates) if dates else None


def plan_recompute() -> dict[str, Any]:
    """Read the database clock, watermark and Silver changes for a Gold run."""
    lookback_minutes = get_settings().gold_watermark_lookback_minutes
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
        cutoff = (
            watermark - timedelta(minutes=lookback_minutes)
            if watermark is not None
            else None
        )
        cursor.execute(
            f"SELECT min(reference_date), count(*) FROM {SILVER_CANDLES} "
            "WHERE %s::timestamptz IS NULL OR updated_at > %s",
            (cutoff, cutoff),
        )
        candle_date, candle_count = cursor.fetchone()
        cursor.execute(
            f"SELECT min(quote_date), count(*) FROM {SILVER_USD_BRL} "
            "WHERE %s::timestamptz IS NULL OR updated_at > %s",
            (cutoff, cutoff),
        )
        quote_date, quote_count = cursor.fetchone()

    changed_dates = [value for value in (candle_date, quote_date) if value]
    recompute_from = min(changed_dates) if changed_dates else None
    return {
        "run_started_at": run_started_at.isoformat(),
        "recompute_from": recompute_from.isoformat() if recompute_from else None,
        "has_changes": recompute_from is not None,
        "rows_read": candle_count + quote_count,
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
    metrics = add_technical_indicators(
        pd.DataFrame(rows, columns=HOURLY_COLUMNS)
    )
    metrics = metrics.loc[metrics["reference_date"] >= recompute_from]
    for column in ("sma_20", "sma_50", "rsi_14", "bb_upper", "bb_lower"):
        metrics[column] = metrics[column].map(
            lambda value: None if pd.isna(value) else float(value)
        )
    return metrics.reset_index(drop=True), rejected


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
        cursor.executemany(statement, records_without_nan(metrics))
        return cursor.rowcount


def build_daily_returns(
    hourly_metrics: pd.DataFrame,
    recompute_from: date,
) -> pd.DataFrame:
    """Aggregate hourly metrics and decompose daily BRL log returns."""
    if hourly_metrics.empty:
        return pd.DataFrame(columns=DAILY_COLUMNS)

    daily_rows: list[dict[str, Any]] = []
    grouped = hourly_metrics.sort_values("open_time").groupby(
        ["symbol", "reference_date"], sort=True
    )
    for (symbol, reference_date), day in grouped:
        last = day.iloc[-1]
        local_hours = day["open_time"].map(
            lambda value: value.astimezone(ZoneInfo("America/Sao_Paulo")).hour
        )
        daily_rows.append(
            {
                "symbol": symbol,
                "reference_date": reference_date,
                "close_usd": last["close_usd"],
                "usd_brl_rate": last["usd_brl_rate"],
                "usd_brl_quote_date": last["usd_brl_quote_date"],
                "close_brl": last["close_brl"],
                "log_return_btc": None,
                "log_return_fx": None,
                "log_return_brl": None,
                "is_complete": bool((local_hours == 23).any()),
                "origin": "sample" if (day["origin"] == "sample").any() else "api",
            }
        )

    for previous, current in zip(daily_rows, daily_rows[1:], strict=False):
        if previous["symbol"] != current["symbol"]:
            continue
        btc = math.log(float(current["close_usd"] / previous["close_usd"]))
        fx = math.log(
            float(current["usd_brl_rate"] / previous["usd_brl_rate"])
        )
        current["log_return_btc"] = btc
        current["log_return_fx"] = fx
        current["log_return_brl"] = btc + fx

    rows_to_write = [
        row for row in daily_rows if row["reference_date"] >= recompute_from
    ]
    return pd.DataFrame(rows_to_write, columns=DAILY_COLUMNS)


def read_daily_inputs(recompute_from: date) -> pd.DataFrame:
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            WITH previous_day AS (
                SELECT max(reference_date) AS reference_date
                FROM gold.hourly_metrics
                WHERE reference_date < %s
            )
            SELECT symbol, open_time, reference_date, close_usd, usd_brl_rate,
                   usd_brl_quote_date, close_brl, origin
            FROM gold.hourly_metrics
            WHERE reference_date >= %s
               OR reference_date = (SELECT reference_date FROM previous_day)
            ORDER BY symbol, open_time
            """,
            (recompute_from, recompute_from),
        )
        return pd.DataFrame(
            cursor.fetchall(),
            columns=[
                "symbol",
                "open_time",
                "reference_date",
                "close_usd",
                "usd_brl_rate",
                "usd_brl_quote_date",
                "close_brl",
                "origin",
            ],
        )


def write_daily_returns(returns: pd.DataFrame) -> int:
    if returns.empty:
        return 0
    statement = """
        INSERT INTO gold.daily_returns (
            symbol, reference_date, close_usd, usd_brl_rate,
            usd_brl_quote_date, close_brl, log_return_btc, log_return_fx,
            log_return_brl, is_complete, origin, updated_at
        ) VALUES (
            %(symbol)s, %(reference_date)s, %(close_usd)s, %(usd_brl_rate)s,
            %(usd_brl_quote_date)s, %(close_brl)s, %(log_return_btc)s,
            %(log_return_fx)s, %(log_return_brl)s, %(is_complete)s,
            %(origin)s, now()
        )
        ON CONFLICT (symbol, reference_date) DO UPDATE SET
            close_usd = EXCLUDED.close_usd,
            usd_brl_rate = EXCLUDED.usd_brl_rate,
            usd_brl_quote_date = EXCLUDED.usd_brl_quote_date,
            close_brl = EXCLUDED.close_brl,
            log_return_btc = EXCLUDED.log_return_btc,
            log_return_fx = EXCLUDED.log_return_fx,
            log_return_brl = EXCLUDED.log_return_brl,
            is_complete = EXCLUDED.is_complete,
            origin = EXCLUDED.origin,
            updated_at = now()
        WHERE (
            gold.daily_returns.close_usd,
            gold.daily_returns.usd_brl_rate,
            gold.daily_returns.usd_brl_quote_date,
            gold.daily_returns.close_brl,
            gold.daily_returns.log_return_btc,
            gold.daily_returns.log_return_fx,
            gold.daily_returns.log_return_brl,
            gold.daily_returns.is_complete,
            gold.daily_returns.origin
        ) IS DISTINCT FROM (
            EXCLUDED.close_usd, EXCLUDED.usd_brl_rate,
            EXCLUDED.usd_brl_quote_date, EXCLUDED.close_brl,
            EXCLUDED.log_return_btc, EXCLUDED.log_return_fx,
            EXCLUDED.log_return_brl, EXCLUDED.is_complete, EXCLUDED.origin
        )
    """
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.executemany(statement, records_without_nan(returns))
        return cursor.rowcount


def read_alert_inputs(
    recompute_from: date,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            WITH previous_candle AS (
                SELECT max(open_time) AS open_time
                FROM gold.hourly_metrics
                WHERE open_time < (%s::date::timestamp
                                   AT TIME ZONE 'America/Sao_Paulo')
            )
            SELECT symbol, open_time, reference_date, close_usd,
                   sma_20, sma_50, rsi_14, bb_upper, bb_lower
            FROM gold.hourly_metrics
            WHERE open_time >= (%s::date::timestamp
                                AT TIME ZONE 'America/Sao_Paulo')
               OR open_time = (SELECT open_time FROM previous_candle)
            ORDER BY symbol, open_time
            """,
            (recompute_from, recompute_from),
        )
        hourly = pd.DataFrame(
            cursor.fetchall(),
            columns=[
                "symbol",
                "open_time",
                "reference_date",
                "close_usd",
                "sma_20",
                "sma_50",
                "rsi_14",
                "bb_upper",
                "bb_lower",
            ],
        )
        cursor.execute(
            """
            WITH previous_day AS (
                SELECT max(reference_date) AS reference_date
                FROM gold.daily_returns
                WHERE reference_date < %s
            )
            SELECT symbol, reference_date, usd_brl_quote_date, log_return_fx
            FROM gold.daily_returns
            WHERE reference_date >= %s
               OR reference_date = (SELECT reference_date FROM previous_day)
            ORDER BY symbol, reference_date
            """,
            (recompute_from, recompute_from),
        )
        daily = pd.DataFrame(
            cursor.fetchall(),
            columns=[
                "symbol",
                "reference_date",
                "usd_brl_quote_date",
                "log_return_fx",
            ],
        )
    return hourly, daily


def reconcile_alerts(alerts: pd.DataFrame, recompute_from: date) -> int:
    """Upsert replacement alerts and delete stale ones in one transaction."""
    interval_start = datetime.combine(
        recompute_from,
        time.min,
        tzinfo=ZoneInfo("America/Sao_Paulo"),
    ).astimezone(timezone.utc)
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT alert_type, symbol, reference_time,
                   observed_value, threshold, message
            FROM gold.alerts
            WHERE reference_time >= %s
            """,
            (interval_start,),
        )
        current = pd.DataFrame(cursor.fetchall(), columns=ALERT_COLUMNS)
        stale = stale_alert_keys(current, alerts, interval_start)
        written = 0
        if not alerts.empty:
            cursor.executemany(
                """
                INSERT INTO gold.alerts (
                    alert_type, symbol, reference_time, observed_value,
                    threshold, message, updated_at
                ) VALUES (
                    %(alert_type)s, %(symbol)s, %(reference_time)s,
                    %(observed_value)s, %(threshold)s, %(message)s, now()
                )
                ON CONFLICT (alert_type, symbol, reference_time) DO UPDATE SET
                    observed_value = EXCLUDED.observed_value,
                    threshold = EXCLUDED.threshold,
                    message = EXCLUDED.message,
                    updated_at = now()
                WHERE (
                    gold.alerts.observed_value,
                    gold.alerts.threshold,
                    gold.alerts.message
                ) IS DISTINCT FROM (
                    EXCLUDED.observed_value,
                    EXCLUDED.threshold,
                    EXCLUDED.message
                )
                """,
                records_without_nan(alerts),
            )
            written += cursor.rowcount
        if stale:
            cursor.executemany(
                """
                DELETE FROM gold.alerts
                WHERE alert_type = %s AND symbol = %s AND reference_time = %s
                """,
                list(stale),
            )
            written += cursor.rowcount
        return written


def commit_watermark(run_started_at: datetime) -> int:
    hook = PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID)
    with hook.get_conn() as connection, connection.cursor() as cursor:
        cursor.execute(
            f"""
            INSERT INTO {CONTROL_GOLD_WATERMARK} (
                pipeline, watermark, updated_at
            ) VALUES ('gold', %s, now())
            ON CONFLICT (pipeline) DO UPDATE SET
                watermark = EXCLUDED.watermark,
                updated_at = now()
            WHERE {CONTROL_GOLD_WATERMARK}.watermark
                  IS DISTINCT FROM EXCLUDED.watermark
            """,
            (run_started_at,),
        )
        return cursor.rowcount
