import os


ENVIRONMENT = {
    "POSTGRES_HOST": "localhost",
    "POSTGRES_PORT": "5432",
    "REALRETURN_DB_NAME": "realreturn",
    "PIPELINE_DB_USER": "pipeline",
    "PIPELINE_DB_PASSWORD": "pipeline",
    "DASHBOARD_DB_USER": "dashboard_reader",
    "BTC_INGESTION_SCHEDULE": "0 * * * *",
    "USD_BRL_INGESTION_SCHEDULE": "0 22 * * 1-5",
    "HISTORICAL_LOAD_DAYS": "90",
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
    os.environ.setdefault(name, value)
