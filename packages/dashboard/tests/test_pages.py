from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pandas as pd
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
