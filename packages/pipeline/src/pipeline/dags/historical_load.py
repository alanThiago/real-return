import logging

from airflow.sdk import Param, dag, task

from pipeline.assets import SILVER_CANDLES, SILVER_USD_BRL
from pipeline.settings import get_settings


settings = get_settings()


@dag(
    dag_id="historical_load",
    schedule="@once",
    catchup=False,
    params={
        "days": Param(
            settings.historical_load_days,
            type="integer",
            minimum=1,
        )
    },
    tags=["real-return"],
)
def historical_load():
    @task(outlets=[SILVER_CANDLES])
    def load_candles():
        logging.info("Historical BTC candle loading will be implemented later.")

    @task(outlets=[SILVER_USD_BRL])
    def load_usd_brl():
        logging.info("Historical USD/BRL loading will be implemented later.")

    load_candles()
    load_usd_brl()


historical_load()

