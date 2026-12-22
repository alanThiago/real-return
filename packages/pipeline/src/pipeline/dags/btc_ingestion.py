from airflow.sdk import dag, get_current_context, task
from airflow.timetables.interval import CronDataIntervalTimetable
from core.sources import BINANCE_BTCUSDT

from pipeline.ingestion import ingestion_pipeline
from pipeline.ingestion.windows import btc_window, manual_hour_window
from pipeline.settings import get_settings


settings = get_settings()


@dag(
    dag_id="btc_ingestion",
    schedule=CronDataIntervalTimetable(
        settings.btc_ingestion_schedule,
        timezone="UTC",
    ),
    catchup=False,
    tags=["real-return"],
)
def btc_ingestion():
    @task
    def build_window():
        context = get_current_context()
        if context.get("data_interval_start") is None:
            return manual_hour_window(context["dag_run"].run_after)
        return btc_window(context["data_interval_start"], context["data_interval_end"])

    ingestion_pipeline.override(group_id="binance")(BINANCE_BTCUSDT, build_window())


btc_ingestion()

