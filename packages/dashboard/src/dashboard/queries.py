from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any

import pandas as pd
import psycopg
import streamlit as st
from core.tables import (
    AUDIT_PIPELINE_RUNS,
    GOLD_ALERTS,
    GOLD_DAILY_RETURNS,
    GOLD_HOURLY_METRICS,
)

from dashboard.settings import get_settings


TTL = get_settings().dashboard_refresh_seconds


def _read(sql: str, params: Mapping[str, Any] | Sequence[Any] | None = None) -> pd.DataFrame:
    settings = get_settings()
    with psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.realreturn_db_name,
        user=settings.dashboard_db_user,
        password=settings.dashboard_db_password.get_secret_value(),
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            columns = [item.name for item in cursor.description or ()]
    return pd.DataFrame(rows, columns=columns)


@st.cache_data(ttl=TTL)
def hourly_metrics(start: datetime, end: datetime) -> pd.DataFrame:
    return _read(
        f"""SELECT * FROM {GOLD_HOURLY_METRICS}
        WHERE open_time >= %(start)s AND open_time < %(end)s
        ORDER BY open_time""",
        {"start": start, "end": end},
    )


@st.cache_data(ttl=TTL)
def daily_returns(start: date, end: date) -> pd.DataFrame:
    return _read(
        f"""SELECT * FROM {GOLD_DAILY_RETURNS}
        WHERE reference_date >= %(start)s AND reference_date <= %(end)s
        ORDER BY reference_date""",
        {"start": start, "end": end},
    )


@st.cache_data(ttl=TTL)
def latest_alerts(limit: int = 20) -> pd.DataFrame:
    return _read(
        f"""SELECT alert_type, reference_time, message FROM {GOLD_ALERTS}
        ORDER BY reference_time DESC LIMIT %(limit)s""",
        {"limit": limit},
    )


@st.cache_data(ttl=TTL)
def latest_references() -> pd.DataFrame:
    return _read(
        f"""SELECT max(open_time) AS last_open_time,
        max(usd_brl_quote_date) AS last_usd_brl_quote_date
        FROM {GOLD_HOURLY_METRICS}"""
    )


@st.cache_data(ttl=TTL)
def displayed_origins(start: datetime, end: datetime) -> pd.DataFrame:
    return _read(
        f"""SELECT origin, min(open_time) AS period_start, max(open_time) AS period_end
        FROM {GOLD_HOURLY_METRICS}
        WHERE open_time >= %(start)s AND open_time < %(end)s
        GROUP BY origin""",
        {"start": start, "end": end},
    )


@st.cache_data(ttl=TTL)
def audit_summary(since: datetime) -> pd.DataFrame:
    return _read(
        f"""SELECT dag_id, run_id, task_id, try_number, source, status, origin,
        rows_written, error_message, started_at, finished_at
        FROM {AUDIT_PIPELINE_RUNS}
        WHERE finished_at >= %(since)s ORDER BY finished_at DESC""",
        {"since": since},
    )
