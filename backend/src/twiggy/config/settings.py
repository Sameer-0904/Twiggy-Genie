from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables and `.env` files."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Twiggy Genie"
    app_env: str = "development"
    debug: bool = True
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Database & Cache
    database_url: str = (
        "postgresql+asyncpg://twiggy:change_me_local_postgres_password@localhost:5432/twiggy_genie"
    )
    redis_url: str = "redis://localhost:6379/0"

    # Security & Supabase Google OAuth
    jwt_secret_key: str = "dev-only-insecure-secret-change-before-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 4320
    eval_token_expire_minutes: int = 1440
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_jwt_secret: str = ""
    oauth_default_redirect_url: str = "http://localhost:3000/auth/callback"

    # CORS, MCP & Rate Limiting
    cors_origins: list[str] = ["http://localhost:3000"]
    rate_limit_default: str = "120/minute"
    mcp_public_base_url: str = "http://localhost:8000"
    mcp_allowed_hosts: list[str] = [
        "127.0.0.1:*",
        "localhost:*",
        "[::1]:*",
        "testserver",
        "testserver:*",
    ]
    mcp_stateless_http: bool = False

    # Genie LLM & MCP Client Configuration
    gemini_api_key: str = ""
    genie_primary_model: str = "gemini-3.1-flash-lite"
    genie_fallback_model: str = "gemini-3.5-flash-lite"
    genie_temperature: float = 0.1
    genie_timeout_seconds: int = 16
    genie_max_retries: int = 1
    genie_title_timeout_seconds: float = 2.0
    genie_max_tool_rounds: int = 8
    genie_mcp_in_process: bool = True
    genie_mcp_url: str = "http://127.0.0.1:8000/mcp"

    # Business Rule Defaults & Lifecycle Simulator
    confirmation_ttl_seconds: int = 300
    high_value_threshold_inr: int = 2000
    enforce_wall_clock_open_hours: bool = False
    order_simulator_step_seconds: int = 15
    enable_background_simulator: bool = True


@lru_cache
def get_settings() -> Settings:
    """Return a cached application Settings instance."""
    return Settings()
