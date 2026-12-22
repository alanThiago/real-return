from airflow.sdk import dag, get_current_context, task
from airflow.timetables.interval import CronDataIntervalTimetable
from core.sources import BCB_USD_BRL

from pipeline.ingestion import ingestion_pipeline
from pipeline.ingestion.windows import usd_brl_window
from pipeline.settings import get_settings


settings = get_settings()


@dag(
    dag_id="usd_brl_ingestion",
    schedule=CronDataIntervalTimetable(
        settings.usd_brl_ingestion_schedule,
        timezone="UTC",
    ),
    catchup=False,
    tags=["real-return"],
)
def usd_brl_ingestion():
    @task
    def build_window():
        context = get_current_context()
        interval_end = context.get("data_interval_end") or context["dag_run"].run_after
        return usd_brl_window(interval_end)

    ingestion_pipeline.override(group_id="bcb")(BCB_USD_BRL, build_window())


usd_brl_ingestion()

