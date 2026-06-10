"""Runtime configuration (env-driven, Pydantic settings)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Core
    database_url: str = "postgresql+psycopg://fmcp:fmcp@localhost:5432/fmcp"
    database_url_async: str = "postgresql+asyncpg://fmcp:fmcp@localhost:5432/fmcp"
    redis_url: str = "redis://localhost:6379/0"
    dataplane_public_url: str = "http://localhost:8000"
    controlplane_public_url: str = "http://localhost:8001"
    log_level: str = "INFO"

    # Encryption (Fernet key, base64). Required in production.
    auth_encryption_key: str = ""

    # Okta OIDC (inbound DCR + token verification)
    okta_oidc_config_url: str = ""
    okta_client_id: str = ""
    okta_client_secret: str = ""
    okta_audience: str = "api://default"
    okta_required_scopes: list[str] = Field(default_factory=lambda: ["openid", "profile", "email"])

    # Control-plane session token verification
    session_jwt_issuer: str = ""
    session_jwt_audience: str = "api://default"

    # Postgres NOTIFY channel for live config invalidation
    config_notify_channel: str = "fmcp_config"


@lru_cache
def get_settings() -> Settings:
    return Settings()
