from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = (
        "mysql+pymysql://scheduler:scheduler@db:3306/scheduler?charset=utf8mb4"
    )
    test_database_url: str | None = None
    secret_key: str = "development-only-secret"
    cookie_secure: bool = False
    require_invite: bool = False
    font_path: str = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
