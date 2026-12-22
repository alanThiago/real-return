import os


ENVIRONMENT = {
    "POSTGRES_HOST": "localhost",
    "POSTGRES_PORT": "5432",
    "REALRETURN_DB_NAME": "realreturn",
    "PIPELINE_DB_USER": "pipeline",
    "PIPELINE_DB_PASSWORD": "pipeline",
    "DASHBOARD_DB_USER": "dashboard_reader",
    "DASHBOARD_DB_PASSWORD": "dashboard_reader",
    "DASHBOARD_REFRESH_SECONDS": "60",
    "BTC_INGESTION_SCHEDULE": "0 * * * *",
    "USD_BRL_INGESTION_SCHEDULE": "0 22 * * 1-5",
    "HISTORICAL_LOAD_DAYS": "90",
    "GOLD_WATERMARK_LOOKBACK_MINUTES": "10",
    "BINANCE_BASE_URL": "https://example.invalid",
    "BCB_SGS_BASE_URL": "https://example.invalid",
    "HTTP_TIMEOUT_SECONDS": "30",
    "INGESTION_RETRIES": "3",
    "INGESTION_RETRY_DELAY_SECONDS": "10",
    "INGESTION_MAX_RETRY_DELAY_SECONDS": "300",
    "SIMULATE_FAILURE": "",
    "SIMULATE_FAILURE_ATTEMPTS": "0",
}

for name, value in ENVIRONMENT.items():
    os.environ[name] = value


# Tests must never inherit configuration from a developer's local .env file.
from dashboard.settings import DashboardSettings  # noqa: E402
from pipeline.settings import PipelineSettings  # noqa: E402


PipelineSettings.model_config["env_file"] = None
DashboardSettings.model_config["env_file"] = None
