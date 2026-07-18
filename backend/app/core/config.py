from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    app_encryption_key: str

    cookie_domain: str = "localhost"
    cookie_secure: bool = True

    session_idle_timeout_minutes: int = 720
    session_absolute_timeout_days: int = 7

    login_max_attempts: int = 5
    login_lockout_minutes: int = 15
    totp_pending_ttl_minutes: int = 5

    totp_issuer: str = "사내 장비제어시스템"

    device_request_timeout_connect: float = 3.0
    device_request_timeout_read: float = 10.0
    device_request_timeout_write: float = 5.0
    device_request_max_retries: int = 2


@lru_cache
def get_settings() -> Settings:
    return Settings()
