from datetime import date
from zoneinfo import ZoneInfo

from airflow.sdk import dag, get_current_context, task

from pipeline.assets import SILVER_CANDLES, SILVER_USD_BRL
from pipeline.audit import on_failure_callback, on_retry_callback, on_success_callback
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

    commit_watermark(
        build_alerts(
            build_daily_returns(build_hourly_metrics(plan_recompute()))
        )
    )


def datetime_at_sao_paulo_midnight(value):
    from datetime import datetime, time, timezone

    return datetime.combine(
        value, time.min, tzinfo=ZoneInfo("America/Sao_Paulo")
    ).astimezone(timezone.utc)


gold()

