from functools import lru_cache
from typing import Annotated

from core.sources import SOURCE_NAMES
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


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
    ingestion_retries: int = Field(ge=0)
    ingestion_retry_delay_seconds: int = Field(gt=0)
    ingestion_max_retry_delay_seconds: int = Field(gt=0)
    simulate_failure: Annotated[set[str], NoDecode]
    simulate_failure_attempts: int = Field(ge=0)
    btc_ingestion_schedule: str
    usd_brl_ingestion_schedule: str
    historical_load_days: int = Field(gt=0, le=3650)
    gold_watermark_lookback_minutes: int = Field(ge=0)

    @field_validator("simulate_failure", mode="before")
    @classmethod
    def parse_simulated_sources(cls, value: object) -> set[str]:
        if isinstance(value, str):
            sources = {name.strip() for name in value.split(",") if name.strip()}
        elif isinstance(value, (set, list, tuple)):
            sources = set(value)
        else:
            raise ValueError("SIMULATE_FAILURE must be a comma-separated string")
        unknown = sources - SOURCE_NAMES
        if unknown:
            valid = ", ".join(sorted(SOURCE_NAMES))
            invalid = ", ".join(sorted(unknown))
            raise ValueError(
                f"unknown SIMULATE_FAILURE source(s): {invalid}; valid names: {valid}"
            )
        return sources


@lru_cache
def get_settings() -> PipelineSettings:
    return PipelineSettings()

