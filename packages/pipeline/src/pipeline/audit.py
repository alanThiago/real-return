from datetime import datetime, timezone
import logging
from typing import Any
from zoneinfo import ZoneInfo

from airflow.providers.postgres.hooks.postgres import PostgresHook

from core.tables import AUDIT_PIPELINE_RUNS
from pipeline.db import REALRETURN_DB_CONNECTION_ID

logger = logging.getLogger(__name__)


def _record(context: dict[str, Any], status: str) -> None:
    try:
        task_instance = context["task_instance"]
        metrics = task_instance.xcom_pull(
            task_ids=task_instance.task_id, key="audit_metrics"
        ) or {}
        task_params = context["task"].params
        if task_params.get("quality_rule"):
            plan_task_id = task_params.get("quality_plan_task_id")
            if plan_task_id:
                plan = task_instance.xcom_pull(task_ids=plan_task_id) or {}
                recompute_from = plan.get("recompute_from")
                window_start = None
                if recompute_from:
                    local_start = datetime.fromisoformat(
                        recompute_from
                    ).replace(tzinfo=ZoneInfo("America/Sao_Paulo"))
                    window_start = local_start.astimezone(timezone.utc)
                metrics = {"window_start": window_start, **metrics}
            else:
                group_id = context["task"].task_group.group_id
                loaded = task_instance.xcom_pull(
                    task_ids=f"{group_id}.load_silver"
                ) or {}
                metrics = {
                    "source": task_params.get("source"),
                    "window_start": loaded.get("start"),
                    "window_end": loaded.get("end"),
                    "origin": loaded.get("origin"),
                    **metrics,
                }
        exception = context.get("exception")
        error_message = str(exception) if exception else None
        if exception and task_params.get("quality_rule"):
            error_message = f"{task_params['quality_rule']}: {exception}"
        PostgresHook(postgres_conn_id=REALRETURN_DB_CONNECTION_ID).run(
            f"""
                INSERT INTO {AUDIT_PIPELINE_RUNS} (
                    dag_id, run_id, task_id, try_number, source,
                    window_start, window_end, status, origin, rows_read,
                    rows_written, rows_rejected, error_message,
                    started_at, finished_at
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
                ON CONFLICT (dag_id, run_id, task_id, try_number) DO UPDATE SET
                    source = EXCLUDED.source,
                    window_start = EXCLUDED.window_start,
                    window_end = EXCLUDED.window_end,
                    status = EXCLUDED.status,
                    origin = EXCLUDED.origin,
                    rows_read = EXCLUDED.rows_read,
                    rows_written = EXCLUDED.rows_written,
                    rows_rejected = EXCLUDED.rows_rejected,
                    error_message = EXCLUDED.error_message,
                    started_at = EXCLUDED.started_at,
                    finished_at = EXCLUDED.finished_at
            """,
            parameters=(
                task_instance.dag_id,
                task_instance.run_id,
                task_instance.task_id,
                task_instance.try_number,
                metrics.get("source"),
                metrics.get("window_start"),
                metrics.get("window_end"),
                status,
                metrics.get("origin"),
                metrics.get("rows_read"),
                metrics.get("rows_written"),
                metrics.get("rows_rejected"),
                error_message,
                task_instance.start_date or datetime.now(timezone.utc),
                datetime.now(timezone.utc),
            ),
        )
    except Exception:
        logger.exception("Could not write task attempt to the audit table")


def on_success_callback(context: dict[str, Any]) -> None:
    _record(context, "success")


def on_retry_callback(context: dict[str, Any]) -> None:
    _record(context, "retry")


def on_failure_callback(context: dict[str, Any]) -> None:
    _record(context, "failed")
