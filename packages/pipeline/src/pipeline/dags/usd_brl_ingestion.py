import logging

from airflow.sdk import dag, task
from airflow.timetables.interval import CronDataIntervalTimetable

from pipeline.assets import SILVER_USD_BRL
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
    @task(outlets=[SILVER_USD_BRL])
    def ingest():
        logging.info("USD/BRL ingestion will be implemented in a future phase.")

    ingest()


usd_brl_ingestion()

