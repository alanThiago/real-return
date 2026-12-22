from datetime import date
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from airflow.providers.common.sql.operators.sql import SQLCheckOperator
from airflow.sdk import dag, get_current_context, task

from pipeline.assets import SILVER_CANDLES, SILVER_USD_BRL
from pipeline.audit import on_failure_callback, on_retry_callback, on_success_callback
from pipeline.db import REALRETURN_DB_CONNECTION_ID
from pipeline.gold import (
    build_alerts as calculate_alerts,
    build_daily_returns as calculate_daily_returns,
    build_hourly_metrics as calculate_hourly_metrics,
    commit_watermark as persist_watermark,
    plan_recompute as create_recompute_plan,
    read_daily_inputs,
    read_alert_inputs,
    read_hourly_inputs,
    reconcile_alerts,
    write_daily_returns,
    write_hourly_metrics,
)


CALLBACKS = {
    "on_success_callback": on_success_callback,
    "on_retry_callback": on_retry_callback,
    "on_failure_callback": on_failure_callback,
}


@dataclass(frozen=True)
class GoldQualityGate:
    task_id: str
    rule: str
    sql: str


GOLD_INTERVAL_CTE = """
{% set plan = ti.xcom_pull(task_ids="plan_recompute") %}
{% set recompute_from = "'" ~ plan["recompute_from"] ~ "'" if plan["recompute_from"] else "NULL" %}
WITH recompute_interval AS (
    SELECT
        {{ recompute_from }}::date AS recompute_from,
        CASE
            WHEN {{ recompute_from }}::date IS NULL
            THEN NULL
            ELSE ({{ recompute_from }}::date::timestamp
                  AT TIME ZONE 'America/Sao_Paulo')
        END AS interval_start
)
"""

GOLD_QUALITY_GATES = (
    GoldQualityGate(
        "check_silver_candles_in_hourly_metrics",
        "every Silver candle with an available quote must be in Gold",
        GOLD_INTERVAL_CTE
        + """
SELECT recompute_from IS NULL OR NOT EXISTS (
    SELECT 1
    FROM silver.candles AS candles
    WHERE candles.open_time >= interval_start
      {% if plan.get("run_started_at") %}
      AND candles.updated_at <= '{{ plan["run_started_at"] }}'::timestamptz
      {% endif %}
      AND EXISTS (
          SELECT 1 FROM silver.usd_brl AS quotes
          WHERE quotes.quote_date <= candles.reference_date
      )
      AND NOT EXISTS (
          SELECT 1 FROM gold.hourly_metrics AS metrics
          WHERE metrics.symbol = candles.symbol
            AND metrics.open_time = candles.open_time
      )
)
FROM recompute_interval
""",
    ),
    GoldQualityGate(
        "check_hourly_money",
        "BRL close and quote dates must be valid in the recomputed interval",
        GOLD_INTERVAL_CTE
        + """
SELECT recompute_from IS NULL OR NOT EXISTS (
    SELECT 1
    FROM gold.hourly_metrics, recompute_interval
    WHERE open_time >= interval_start
      AND (close_brl <> close_usd * usd_brl_rate
           OR usd_brl_quote_date > reference_date)
)
FROM recompute_interval
""",
    ),
    GoldQualityGate(
        "check_technical_indicators",
        "RSI and Bollinger bands must be in their valid ranges",
        GOLD_INTERVAL_CTE
        + """
SELECT recompute_from IS NULL OR NOT EXISTS (
    SELECT 1
    FROM gold.hourly_metrics, recompute_interval
    WHERE open_time >= interval_start
      AND (
          (rsi_14 IS NOT NULL AND (rsi_14 < 0 OR rsi_14 > 100))
          OR (
              bb_lower IS NOT NULL AND sma_20 IS NOT NULL AND bb_upper IS NOT NULL
              AND NOT (bb_lower <= sma_20 AND sma_20 <= bb_upper)
          )
      )
)
FROM recompute_interval
""",
    ),
    GoldQualityGate(
        "check_return_decomposition",
        "BTC and FX log returns must decompose the BRL return",
        GOLD_INTERVAL_CTE
        + """
SELECT recompute_from IS NULL OR NOT EXISTS (
    SELECT 1
    FROM gold.daily_returns, recompute_interval
    WHERE reference_date >= recompute_from
      AND log_return_btc IS NOT NULL
      AND log_return_fx IS NOT NULL
      AND log_return_brl IS NOT NULL
      AND abs(log_return_btc + log_return_fx - log_return_brl) >= 1e-9
)
FROM recompute_interval
""",
    ),
    GoldQualityGate(
        "check_alert_condition_entry",
        "hourly alerts must only exist on condition entry",
        GOLD_INTERVAL_CTE
        + """
SELECT recompute_from IS NULL OR NOT EXISTS (
    SELECT 1
    FROM gold.alerts AS alerts
    JOIN gold.hourly_metrics AS current
      ON current.symbol = alerts.symbol
     AND current.open_time = alerts.reference_time
    JOIN LATERAL (
        SELECT previous.*
        FROM gold.hourly_metrics AS previous
        WHERE previous.symbol = current.symbol
          AND previous.open_time < current.open_time
        ORDER BY previous.open_time DESC
        LIMIT 1
    ) AS previous ON true
    CROSS JOIN recompute_interval
    WHERE alerts.reference_time >= interval_start
      AND (
          (alerts.alert_type = 'rsi_overbought' AND previous.rsi_14 > 70)
          OR (alerts.alert_type = 'rsi_oversold' AND previous.rsi_14 < 30)
          OR (alerts.alert_type = 'bb_upper_break'
              AND previous.close_usd > previous.bb_upper)
          OR (alerts.alert_type = 'bb_lower_break'
              AND previous.close_usd < previous.bb_lower)
      )
)
FROM recompute_interval
""",
    ),
)


@dag(
    dag_id="gold",
    schedule=(SILVER_CANDLES | SILVER_USD_BRL),
    catchup=False,
    max_active_runs=1,
    tags=["real-return"],
)
def gold():
    def push_metrics(metrics):
        get_current_context()["task_instance"].xcom_push(
            key="audit_metrics", value=metrics
        )

    @task(**CALLBACKS)
    def plan_recompute():
        plan = create_recompute_plan()
        window_start = None
        if plan["recompute_from"]:
            window_start = datetime_at_sao_paulo_midnight(
                date.fromisoformat(plan["recompute_from"])
            ).isoformat()
        push_metrics(
            {
                "window_start": window_start,
                "rows_read": plan["rows_read"],
                "rows_written": 0,
                "rows_rejected": 0,
            }
        )
        return plan

    @task(**CALLBACKS)
    def build_hourly_metrics(plan):
        if not plan["has_changes"]:
            push_metrics({"rows_read": 0, "rows_written": 0, "rows_rejected": 0})
            return plan
        recompute_from = date.fromisoformat(plan["recompute_from"])
        candles, quotes = read_hourly_inputs(recompute_from)
        metrics, rejected = calculate_hourly_metrics(
            candles, quotes, recompute_from
        )
        written = write_hourly_metrics(metrics)
        push_metrics(
            {
                "window_start": datetime_at_sao_paulo_midnight(
                    recompute_from
                ).isoformat(),
                "rows_read": len(candles) + len(quotes),
                "rows_written": written,
                "rows_rejected": rejected,
            }
        )
        return plan

    @task(**CALLBACKS)
    def build_daily_returns(plan):
        if not plan["has_changes"]:
            push_metrics({"rows_read": 0, "rows_written": 0, "rows_rejected": 0})
            return plan
        recompute_from = date.fromisoformat(plan["recompute_from"])
        hourly_metrics = read_daily_inputs(recompute_from)
        returns = calculate_daily_returns(hourly_metrics, recompute_from)
        written = write_daily_returns(returns)
        push_metrics(
            {
                "window_start": datetime_at_sao_paulo_midnight(
                    recompute_from
                ).isoformat(),
                "rows_read": len(hourly_metrics),
                "rows_written": written,
                "rows_rejected": 0,
            }
        )
        return plan

    @task(**CALLBACKS)
    def build_alerts(plan):
        if not plan["has_changes"]:
            push_metrics({"rows_read": 0, "rows_written": 0, "rows_rejected": 0})
            return plan
        recompute_from = date.fromisoformat(plan["recompute_from"])
        hourly_metrics, daily_returns = read_alert_inputs(recompute_from)
        alerts = calculate_alerts(
            hourly_metrics, daily_returns, recompute_from
        )
        written = reconcile_alerts(alerts, recompute_from)
        push_metrics(
            {
                "window_start": datetime_at_sao_paulo_midnight(
                    recompute_from
                ).isoformat(),
                "rows_read": len(hourly_metrics) + len(daily_returns),
                "rows_written": written,
                "rows_rejected": 0,
            }
        )
        return plan

    @task(**CALLBACKS)
    def commit_watermark(plan):
        from datetime import datetime

        written = persist_watermark(
            datetime.fromisoformat(plan["run_started_at"])
        )
        push_metrics(
            {
                "window_start": (
                    datetime_at_sao_paulo_midnight(
                        date.fromisoformat(plan["recompute_from"])
                    ).isoformat()
                    if plan["recompute_from"]
                    else None
                ),
                "rows_read": 0,
                "rows_written": written,
                "rows_rejected": 0,
            }
        )

    plan = plan_recompute()
    hourly = build_hourly_metrics(plan)
    daily = build_daily_returns(hourly)
    alerts = build_alerts(daily)
    gates = []
    for gate in GOLD_QUALITY_GATES:
        check = SQLCheckOperator(
            task_id=gate.task_id,
            conn_id=REALRETURN_DB_CONNECTION_ID,
            sql=gate.sql,
            retries=0,
            params={
                "quality_rule": gate.rule,
                "quality_plan_task_id": "plan_recompute",
            },
            **CALLBACKS,
        )
        alerts >> check
        gates.append(check)
    watermark = commit_watermark(alerts)
    gates >> watermark


def datetime_at_sao_paulo_midnight(value):
    from datetime import datetime, time, timezone

    return datetime.combine(
        value, time.min, tzinfo=ZoneInfo("America/Sao_Paulo")
    ).astimezone(timezone.utc)


gold()

