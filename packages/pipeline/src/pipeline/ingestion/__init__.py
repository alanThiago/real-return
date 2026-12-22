from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any

import pandas as pd
import pandera.pandas as pa
import requests
from airflow.providers.common.sql.operators.sql import SQLCheckOperator
from airflow.sdk import Asset, get_current_context, task, task_group
from airflow.sdk.exceptions import AirflowFailException
from core.sources import BCB_USD_BRL, BINANCE_BTCUSDT

from pipeline.assets import SILVER_CANDLES, SILVER_USD_BRL
from pipeline.audit import on_failure_callback, on_retry_callback, on_success_callback
from pipeline.bronze import read_bronze, write_bronze as persist_bronze
from pipeline.clients import bcb, binance
from pipeline.contracts import (
    BCB_SCHEMA,
    BINANCE_SCHEMA,
    bcb_payload_to_frame,
    binance_payload_to_frame,
)
from pipeline.ingestion.resilience import (
    is_unavailability,
    should_simulate_failure,
    should_use_sample,
)
from pipeline.samples import load_sample
from pipeline.settings import get_settings
from pipeline.silver import load_from_bronze, loaded_range
from pipeline.db import REALRETURN_DB_CONNECTION_ID

CALLBACKS = {
    "on_success_callback": on_success_callback,
    "on_retry_callback": on_retry_callback,
    "on_failure_callback": on_failure_callback,
}
EXTERNAL_APIS_POOL = "external_apis"
logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass(frozen=True)
class QualityGate:
    task_id: str
    rule: str
    sql: str


LOADED_RANGE_CTE = """
{% set loaded_range = ti.xcom_pull(task_ids=task.task_group.group_id ~ ".load_silver") %}
WITH loaded_range AS (
    SELECT
        {{ "'" ~ loaded_range["start"] ~ "'" if loaded_range["start"] else "NULL" }}::timestamptz AS range_start,
        {{ "'" ~ loaded_range["end"] ~ "'" if loaded_range["end"] else "NULL" }}::timestamptz AS range_end
)
"""

BINANCE_QUALITY_GATES = (
    QualityGate(
        "check_no_nulls",
        "candles must not contain null columns in the loaded range",
        LOADED_RANGE_CTE
        + """
SELECT range_start IS NULL OR range_end IS NULL OR NOT EXISTS (
    SELECT 1
    FROM silver.candles
    WHERE open_time >= range_start AND open_time < range_end
      AND (
          symbol IS NULL OR open_time IS NULL OR close_time IS NULL
          OR open IS NULL OR high IS NULL OR low IS NULL OR close IS NULL
          OR volume IS NULL OR quote_volume IS NULL OR trade_count IS NULL
          OR reference_date IS NULL OR origin IS NULL OR updated_at IS NULL
      )
)
FROM loaded_range
""",
    ),
    QualityGate(
        "check_unique_open_time",
        "candles must not repeat open_time in the loaded range",
        LOADED_RANGE_CTE
        + """
SELECT range_start IS NULL OR range_end IS NULL OR NOT EXISTS (
    SELECT 1
    FROM silver.candles
    WHERE open_time >= range_start AND open_time < range_end
    GROUP BY open_time
    HAVING count(*) > 1
)
FROM loaded_range
""",
    ),
    QualityGate(
        "check_positive_prices",
        "candle prices must be greater than zero in the loaded range",
        LOADED_RANGE_CTE
        + """
SELECT range_start IS NULL OR range_end IS NULL OR NOT EXISTS (
    SELECT 1
    FROM silver.candles
    WHERE open_time >= range_start AND open_time < range_end
      AND (open <= 0 OR high <= 0 OR low <= 0 OR close <= 0)
)
FROM loaded_range
""",
    ),
    QualityGate(
        "check_high_not_below_low",
        "candle high must be greater than or equal to low",
        LOADED_RANGE_CTE
        + """
SELECT range_start IS NULL OR range_end IS NULL OR NOT EXISTS (
    SELECT 1
    FROM silver.candles
    WHERE open_time >= range_start AND open_time < range_end
      AND high < low
)
FROM loaded_range
""",
    ),
    QualityGate(
        "check_no_hourly_gaps",
        "candle count must equal the loaded range hour count",
        LOADED_RANGE_CTE
        + """
SELECT
    range_start IS NULL
    OR range_end IS NULL
    OR count(candles.open_time)
       = extract(epoch FROM (range_end - range_start))::bigint / 3600
FROM loaded_range
LEFT JOIN silver.candles AS candles
  ON candles.open_time >= range_start AND candles.open_time < range_end
GROUP BY range_start, range_end
""",
    ),
)

BCB_QUALITY_GATES = (
    QualityGate(
        "check_no_nulls",
        "USD/BRL quotes must not contain null columns in the loaded range",
        LOADED_RANGE_CTE
        + """
SELECT range_start IS NULL OR range_end IS NULL OR NOT EXISTS (
    SELECT 1
    FROM silver.usd_brl
    WHERE quote_date >= (range_start AT TIME ZONE 'America/Sao_Paulo')::date
      AND quote_date <= ((range_end - interval '1 microsecond')
                         AT TIME ZONE 'America/Sao_Paulo')::date
      AND (quote_date IS NULL OR rate IS NULL OR origin IS NULL OR updated_at IS NULL)
)
FROM loaded_range
""",
    ),
    QualityGate(
        "check_positive_rate",
        "USD/BRL rates must be greater than zero in the loaded range",
        LOADED_RANGE_CTE
        + """
SELECT range_start IS NULL OR range_end IS NULL OR NOT EXISTS (
    SELECT 1
    FROM silver.usd_brl
    WHERE quote_date >= (range_start AT TIME ZONE 'America/Sao_Paulo')::date
      AND quote_date <= ((range_end - interval '1 microsecond')
                         AT TIME ZONE 'America/Sao_Paulo')::date
      AND rate <= 0
)
FROM loaded_range
""",
    ),
    QualityGate(
        "check_no_future_quote",
        "USD/BRL quote dates must not be in the future in Sao Paulo",
        LOADED_RANGE_CTE
        + """
SELECT range_start IS NULL OR range_end IS NULL OR NOT EXISTS (
    SELECT 1
    FROM silver.usd_brl
    WHERE quote_date >= (range_start AT TIME ZONE 'America/Sao_Paulo')::date
      AND quote_date <= ((range_end - interval '1 microsecond')
                         AT TIME ZONE 'America/Sao_Paulo')::date
      AND quote_date > (CURRENT_TIMESTAMP AT TIME ZONE 'America/Sao_Paulo')::date
)
FROM loaded_range
""",
    ),
)


@dataclass(frozen=True)
class SourceConfig:
    name: str
    client: Callable[[dict[str, str]], list[dict[str, Any]]]
    payload_to_frame: Callable[[Any], pd.DataFrame]
    schema: pa.DataFrameSchema
    silver_asset: Asset
    silver_sql: str
    silver_bind_parameters: dict[str, Any]
    quality_gates: tuple[QualityGate, ...]


SOURCES = {
    BINANCE_BTCUSDT: SourceConfig(
        BINANCE_BTCUSDT,
        binance.fetch,
        binance_payload_to_frame,
        BINANCE_SCHEMA,
        SILVER_CANDLES,
        "binance.sql",
        {"symbol": "BTCUSDT"},
        BINANCE_QUALITY_GATES,
    ),
    BCB_USD_BRL: SourceConfig(
        BCB_USD_BRL,
        bcb.fetch,
        bcb_payload_to_frame,
        BCB_SCHEMA,
        SILVER_USD_BRL,
        "bcb.sql",
        {},
        BCB_QUALITY_GATES,
    ),
}


def _push_metrics(metrics: dict[str, Any]) -> None:
    get_current_context()["task_instance"].xcom_push(
        key="audit_metrics", value=metrics
    )


@task_group
def ingestion_pipeline(source: str, window: dict[str, str]):
    config = SOURCES[source]

    @task(
        retries=settings.ingestion_retries,
        retry_delay=timedelta(seconds=settings.ingestion_retry_delay_seconds),
        retry_exponential_backoff=True,
        max_retry_delay=timedelta(
            seconds=settings.ingestion_max_retry_delay_seconds
        ),
        pool=EXTERNAL_APIS_POOL,
        **CALLBACKS,
    )
    def extract(source_name: str, requested_window: dict[str, str]):
        task_instance = get_current_context()["task_instance"]
        metrics = {
            "source": source_name,
            "window_start": requested_window["start"],
            "window_end": requested_window["end"],
            "origin": "api",
        }
        _push_metrics(metrics)
        try:
            if should_simulate_failure(
                source_name,
                settings.simulate_failure,
                settings.simulate_failure_attempts,
                task_instance.try_number,
            ):
                raise requests.ConnectionError(
                    "Falha simulada por SIMULATE_FAILURE"
                )
            pages = SOURCES[source_name].client(requested_window)
            origin = "api"
        except requests.RequestException as error:
            if not is_unavailability(error):
                raise AirflowFailException(str(error)) from error
            if not should_use_sample(
                error, task_instance.try_number, settings.ingestion_retries
            ):
                raise
            logger.warning(
                "Source %s unavailable on final attempt; using sample snapshot",
                source_name,
            )
            pages = load_sample(source_name)
            origin = "sample"
        pages = [{**page, "origin": origin} for page in pages]
        if pages:
            metrics["window_start"] = pages[0]["window_start"]
            metrics["window_end"] = pages[-1]["window_end"]
        metrics["origin"] = origin
        metrics["rows_read"] = sum(len(page["payload"]) for page in pages)
        _push_metrics(metrics)
        return pages

    @task(**CALLBACKS)
    def write_bronze(source_name: str, pages: list[dict[str, Any]]):
        run_id = get_current_context()["run_id"]
        written_windows = []
        for page in pages:
            page_window = {
                "start": page["window_start"],
                "end": page["window_end"],
            }
            persist_bronze(
                source_name,
                page_window,
                page["payload"],
                page["origin"],
                run_id,
            )
            written_windows.append({**page_window, "origin": page["origin"]})
        _push_metrics(
            {
                "source": source_name,
                "window_start": pages[0]["window_start"] if pages else None,
                "window_end": pages[-1]["window_end"] if pages else None,
                "origin": pages[0]["origin"] if pages else None,
                "rows_written": len(pages),
            }
        )
        return written_windows

    @task(**CALLBACKS)
    def validate_contract(
        source_name: str, written_windows: list[dict[str, str]]
    ):
        source_config = SOURCES[source_name]
        window_starts = [window["start"] for window in written_windows]
        payloads = read_bronze(source_name, window_starts)
        frames = [source_config.payload_to_frame(payload) for payload in payloads]
        frame = (
            pd.concat(frames, ignore_index=True)
            if frames
            else source_config.payload_to_frame([])
        )
        metrics = {
            "source": source_name,
            "window_start": window_starts[0] if window_starts else None,
            "window_end": written_windows[-1]["end"] if written_windows else None,
            "origin": written_windows[0]["origin"] if written_windows else None,
            "rows_read": len(frame),
            "rows_rejected": 0,
        }
        _push_metrics(metrics)
        try:
            source_config.schema.validate(frame, lazy=True)
        except pa.errors.SchemaErrors:
            metrics["rows_rejected"] = len(frame)
            _push_metrics(metrics)
            raise

    @task(retries=0, **CALLBACKS)
    def load_silver(
        source_name: str,
        written_windows: list[dict[str, str]],
        execution_window: dict[str, str],
    ):
        source_config = SOURCES[source_name]
        interval = loaded_range(written_windows)
        metrics = {
            "source": source_name,
            "window_start": interval["start"],
            "window_end": interval["end"],
            "origin": interval["origin"],
        }
        _push_metrics(metrics)
        metrics.update(
            load_from_bronze(
                source_config.silver_sql,
                source_name,
                written_windows,
                execution_window["end"],
                source_config.silver_bind_parameters,
            )
        )
        _push_metrics(metrics)
        return interval

    @task(outlets=[config.silver_asset], retries=0, **CALLBACKS)
    def publish_silver(source_name: str):
        logger.info("Silver asset is ready for source %s", source_name)

    pages = extract(source, window)
    written_windows = write_bronze(source, pages)
    contract_validated = validate_contract(source, written_windows)
    interval = load_silver(source, written_windows, window)
    contract_validated >> interval
    checks = []
    for gate in config.quality_gates:
        check = SQLCheckOperator(
            task_id=gate.task_id,
            conn_id=REALRETURN_DB_CONNECTION_ID,
            sql=gate.sql,
            retries=0,
            params={"source": source, "quality_rule": gate.rule},
            **CALLBACKS,
        )
        interval >> check
        checks.append(check)
    published = publish_silver(source)
    checks >> published
