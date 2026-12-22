import logging

from airflow.sdk import dag, task
from airflow.timetables.interval import CronDataIntervalTimetable

from pipeline.assets import SILVER_CANDLES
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
    @task(outlets=[SILVER_CANDLES])
    def ingest():
        logging.info("BTC ingestion will be implemented in a future phase.")

    ingest()


btc_ingestion()

