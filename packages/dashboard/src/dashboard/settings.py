from functools import lru_cache

from pydantic import PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DashboardSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_host: str
    postgres_port: int
    realreturn_db_name: str
    dashboard_db_user: str
    dashboard_db_password: SecretStr
    dashboard_refresh_seconds: PositiveInt


@lru_cache
def get_settings() -> DashboardSettings:
    return DashboardSettings()

