from airflow.sdk import Param, dag, get_current_context, task

from pipeline.ingestion import SOURCE_BCB, SOURCE_BINANCE, ingestion_pipeline
from pipeline.ingestion.windows import historical_window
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
            maximum=3650,
        )
    },
    tags=["real-return"],
)
def historical_load():
    @task
    def build_window():
        context = get_current_context()
        return historical_window(
            context["dag_run"].run_after, context["params"]["days"]
        )

    window = build_window()
    ingestion_pipeline.override(group_id="binance")(SOURCE_BINANCE, window)
    ingestion_pipeline.override(group_id="bcb")(SOURCE_BCB, window)


historical_load()

