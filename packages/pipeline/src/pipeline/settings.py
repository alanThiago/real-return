from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class PipelineSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str
    postgres_port: int
    realreturn_db_name: str
    pipeline_db_user: str
    pipeline_db_password: SecretStr
    dashboard_db_user: str
    binance_base_url: str
    bcb_sgs_base_url: str
    http_timeout_seconds: float = Field(gt=0)
    btc_ingestion_schedule: str
    usd_brl_ingestion_schedule: str
    historical_load_days: int = Field(gt=0, le=3650)


@lru_cache
def get_settings() -> PipelineSettings:
    return PipelineSettings()

