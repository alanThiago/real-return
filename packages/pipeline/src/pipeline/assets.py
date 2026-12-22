from airflow.sdk import Asset

from pipeline.settings import get_settings


settings = get_settings()
asset_base_uri = (
    f"postgres://{settings.postgres_host}:{settings.postgres_port}/"
    f"{settings.realreturn_db_name}"
)

SILVER_CANDLES = Asset(
    name="silver_candles",
    uri=f"{asset_base_uri}/silver/candles",
)
SILVER_USD_BRL = Asset(
    name="silver_usd_brl",
    uri=f"{asset_base_uri}/silver/usd_brl",
)

