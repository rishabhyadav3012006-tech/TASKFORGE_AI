"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for TASKFORGE AI."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="TASKFORGE AI")
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    max_scan_file_size_bytes: int = Field(default=1_048_576)  # 1 MiB per source file

    # Database & Security (Phase 9)
    database_url: str = Field(default="sqlite:///./taskforge.db")
    secret_key: str = Field(default="dev-insecure-change-me-in-production")
    access_token_expire_minutes: int = Field(default=1440)
    cors_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    # LLM configuration (Phase 3+)
    llm_provider: str = Field(default="auto")  # auto | openai | anthropic | gemini | local
    llm_model: str = Field(default="gpt-4o-mini")
    llm_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    llm_seed: int = Field(default=42)
    openai_api_key: str | None = Field(default=None)
    anthropic_api_key: str | None = Field(default=None)
    gemini_api_key: str | None = Field(default=None)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
