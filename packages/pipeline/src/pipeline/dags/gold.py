from airflow.sdk import dag, get_current_context, task

from pipeline.assets import SILVER_CANDLES, SILVER_USD_BRL
from pipeline.audit import on_failure_callback, on_retry_callback, on_success_callback
from pipeline.gold import plan_recompute as create_recompute_plan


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
    @task(**CALLBACKS)
    def plan_recompute():
        plan = create_recompute_plan()
        window_start = None
        if plan["recompute_from"]:
            window_start = (
                f'{plan["recompute_from"]}T03:00:00+00:00'
            )
        get_current_context()["task_instance"].xcom_push(
            key="audit_metrics",
            value={
                "window_start": window_start,
                "rows_read": plan["rows_read"],
                "rows_written": 0,
                "rows_rejected": 0,
            },
        )
        return plan

    plan_recompute()


gold()

