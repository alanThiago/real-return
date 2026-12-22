import logging

from airflow.sdk import dag, task

from pipeline.assets import SILVER_CANDLES, SILVER_USD_BRL


@dag(
    dag_id="gold",
    schedule=(SILVER_CANDLES | SILVER_USD_BRL),
    catchup=False,
    tags=["real-return"],
)
def gold():
    @task
    def build_gold():
        logging.info("Gold building will be implemented in a future phase.")

    build_gold()


gold()

