import pytest
from pydantic import ValidationError

from conftest import ENVIRONMENT
from dashboard.settings import DashboardSettings
from pipeline.settings import PipelineSettings


def settings_with(simulate_failure: str) -> PipelineSettings:
    return PipelineSettings(
        postgres_host="localhost",
        postgres_port=5432,
        realreturn_db_name="realreturn",
        pipeline_db_user="pipeline",
        pipeline_db_password="pipeline",
        dashboard_db_user="dashboard_reader",
        binance_base_url="https://example.invalid",
        bcb_sgs_base_url="https://example.invalid",
        http_timeout_seconds=30,
        ingestion_retries=3,
        ingestion_retry_delay_seconds=10,
        ingestion_max_retry_delay_seconds=300,
        simulate_failure=simulate_failure,
        simulate_failure_attempts=0,
        btc_ingestion_schedule="0 * * * *",
        usd_brl_ingestion_schedule="0 22 * * 1-5",
        historical_load_days=90,
        gold_watermark_lookback_minutes=10,
    )


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [
        ("", set()),
        ("binance_btcusdt", {"binance_btcusdt"}),
        (
            "binance_btcusdt, bcb_usd_brl",
            {"binance_btcusdt", "bcb_usd_brl"},
        ),
    ],
)
def test_simulate_failure_parses_source_names(raw_value, expected):
    assert settings_with(raw_value).simulate_failure == expected


def test_simulate_failure_rejects_unknown_source():
    with pytest.raises(ValidationError, match="valid names: bcb_usd_brl, binance_btcusdt"):
        settings_with("unknown_source")


def test_gold_watermark_lookback_rejects_negative_minutes():
    settings = settings_with("").model_dump()
    settings["gold_watermark_lookback_minutes"] = -1

    with pytest.raises(ValidationError):
        PipelineSettings(**settings)


@pytest.mark.parametrize(
    "settings_class", [PipelineSettings, DashboardSettings]
)
def test_all_settings_fields_have_isolated_test_environment_values(
    settings_class,
):
    for field_name in settings_class.model_fields:
        variable_name = field_name.upper()
        assert variable_name in ENVIRONMENT, (
            f"missing test environment variable: {variable_name}"
        )
