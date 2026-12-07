from decimal import Decimal
from functools import lru_cache
from typing import Annotated, Literal, cast

from fastapi import Depends, Request
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["local", "test", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_json: bool = False
    database_url: str = "postgresql+asyncpg://paperwise:paperwise@localhost:5432/paperwise"
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint_url: str = "http://localhost:8333"
    s3_region: str = "us-east-1"
    s3_access_key: str = "paperwise"
    s3_secret_key: SecretStr = SecretStr("paperwise-local-secret")
    s3_bucket: str = "paperwise"
    max_upload_bytes: int = 20 * 1024 * 1024
    deepseek_api_key: SecretStr | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-flash"
    llm_thinking: bool = False
    llm_timeout_seconds: float = 120.0
    # USD per million tokens; the cost of a call is not stored unless all three are set.
    llm_price_input_per_mtok: Decimal | None = None
    llm_price_cached_input_per_mtok: Decimal | None = None
    llm_price_output_per_mtok: Decimal | None = None
    extraction_max_pages: int = 20
    extraction_render_dpi: int = 150
    extraction_max_image_side_px: int = 2000
    # Currency code -> largest gross total that may be approved without review, as JSON:
    # {"RUB": 500000, "USD": 5000}. Empty means no limit; other currencies then go to review.
    auto_approve_max_amount: dict[str, Decimal] = {}


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_app_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
