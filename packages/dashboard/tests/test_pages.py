from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.dataframe_util import convert_arrow_bytes_to_pandas_df
from streamlit.testing.v1 import AppTest


APP = Path(__file__).parents[1] / "src" / "dashboard" / "app.py"
NOW = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)


def frames(sample: bool = False, empty: bool = False):
    origin = "sample" if sample else "api"
    references = pd.DataFrame(
        {"last_open_time": [NOW], "last_usd_brl_quote_date": [date.today()]}
    )
    origins = pd.DataFrame(
        {"origin": [origin], "period_start": [NOW], "period_end": [NOW]}
    )
    hours = pd.DataFrame(
        {
            "open_time": [NOW],
            "close_usd": [Decimal("100000.00000000")],
            "usd_brl_rate": [5.25],
            "usd_brl_quote_date": [date.today()],
            "close_brl": [Decimal("525000.00000000")],
            "sma_20": [99_000.0],
            "bb_upper": [101_000.0],
            "bb_lower": [97_000.0],
            "rsi_14": [55.0],
        }
    )
    days = pd.DataFrame(
        {
            "reference_date": [date.today()],
            "is_complete": [True],
            "log_return_brl": [0.01],
            "log_return_btc": [0.008],
            "log_return_fx": [0.002],
        }
    )
    alerts = pd.DataFrame(
        {"alert_type": ["rsi_overbought"], "reference_time": [NOW], "message": ["Alerta"]}
    )
    runs = pd.DataFrame(
        {
            "dag_id": ["btc_ingestion"],
            "run_id": ["run"],
            "task_id": ["silver_loader"],
            "try_number": [1],
            "source": ["binance_btcusdt"],
            "status": ["success"],
            "origin": [origin],
            "rows_written": [1],
            "error_message": [None],
            "started_at": [NOW],
            "finished_at": [NOW],
        }
    )
    if sample:
        failed = runs.iloc[0].to_dict()
        failed.update(
            dag_id="gold",
            task_id="check_silver_candles_in_hourly_metrics",
            status="failed",
            origin=None,
            rows_written=None,
            error_message="Velas presentes na Gold: Test failed.\nQuery:\nSELECT :date: FROM gold.hourly_metrics",
        )
        runs = pd.concat([runs, pd.DataFrame([failed])], ignore_index=True)
    if empty:
        origins = origins.iloc[0:0]
        hours = hours.iloc[0:0]
        days = days.iloc[0:0]
        alerts = alerts.iloc[0:0]
    return references, origins, hours, days, alerts, runs


def run_app(*, sample: bool = False, empty: bool = False, page: str = "Investidor") -> AppTest:
    references, origins, hours, days, alerts, runs = frames(sample, empty)
    with patch.multiple(
        "dashboard.queries",
        latest_references=lambda: references,
        displayed_origins=lambda start, end: origins,
        hourly_metrics=lambda start, end: hours,
        daily_returns=lambda start, end: days,
        latest_alerts=lambda limit=20: alerts,
        audit_summary=lambda since: runs,
    ):
        app = AppTest.from_file(str(APP)).run(timeout=10)
        if page != "Investidor":
            app.sidebar.radio[0].set_value(page).run(timeout=10)
        return app


def test_investor_page_renders_with_data():
    app = run_app()
    assert not app.exception
    assert "Real Return — Investidor" in [title.value for title in app.title]
    assert len(app.table) == 1
    assert app.table[0].proto.hide_index
    assert not app.dataframe


def test_investor_page_renders_loading_state_without_data():
    app = run_app(empty=True)
    assert not app.exception
    assert any("histórico está sendo carregado" in info.value for info in app.info)
    assert not app.table


def test_sample_warning_is_visible():
    app = run_app(sample=True)
    assert not app.exception
    assert any("retrato de amostra" in warning.value for warning in app.warning)


def test_data_health_page_renders():
    app = run_app(sample=True, page="Saúde dos dados")
    assert not app.exception
    assert "Saúde dos dados" in [title.value for title in app.title]
    assert len(app.table) == 2
    assert all(table.proto.hide_index for table in app.table)
    assert not app.dataframe
    latest, problems = [table.value for table in app.table]
    assert list(latest.columns) == ["Horário", "DAG", "Status", "Linhas gravadas"]
    assert list(problems.columns) == ["Horário", "DAG", "Tarefa", "Status", "Origem", "Problema"]
    assert list(problems["Problema"]) == ["", "Velas presentes na Gold"]
    assert list(problems["Status"]) == ["sucesso", "falhou"]
    assert problems["Origem"].iloc[0] == "amostra"
    chart = app.get("vega_lite_chart")[0].proto
    volume = convert_arrow_bytes_to_pandas_df(chart.datasets[0].data.data)
    assert list(volume["source"]) == ["BTC (Binance)"]


def test_data_health_problem_summary_omits_sql_and_escapes_shortcodes():
    from dashboard.audit import format_audit_table, problem_summary

    assert problem_summary("A" * 205 + "\nSELECT 1") == "A" * 200
    assert problem_summary("Erro. Query: SELECT 1") == "Erro."
    _, _, _, _, _, runs = frames(sample=True)
    runs.loc[0, "error_message"] = "Falha no campo :date:\nSELECT 1"
    table = format_audit_table(runs, ["finished_at", "status", "error_message"])
    assert table.loc[0, "Problema"] == r"Falha no campo \:date\:"
