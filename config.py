"""
MailPilot AI - Centralized Configuration
=========================================
All environment-driven configuration lives here. Nothing else in the
application should call `os.environ` directly for settings that belong
here - this keeps configuration auditable in one place and makes it easy
to verify that no secrets are hard-coded or logged.
"""
from __future__ import annotations

import os
import secrets
from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Application -----------------------------------------------------
    app_name: str = "MailPilot AI"
    app_version: str = "1.0.0"
    app_env: str = "development"
    app_secret_key: str = secrets.token_urlsafe(32)
    log_level: str = "INFO"
    host: str = "127.0.0.1"
    port: int = 8000

    # --- Database ----------------------------------------------------------
    database_url: str = "sqlite:///./data/mailpilot.db"

    # --- AI Provider API Keys --------------------------------------------
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None

    # --- AI Provider Models ------------------------------------------------
    openai_model: str = "gpt-4o-mini"
    anthropic_model: str = "claude-3-5-sonnet-20241022"
    gemini_model: str = "gemini-1.5-flash"

    # --- Provider routing / fallback chain --------------------------------
    primary_ai_provider: str = "openai"
    fallback_ai_provider: str = "anthropic"
    secondary_fallback_ai_provider: str = "gemini"

    # --- Per-task provider routing (optional overrides) -------------------
    task_provider_classification: Optional[str] = "gemini"
    task_provider_analysis: Optional[str] = "anthropic"
    task_provider_reply_generation: Optional[str] = "openai"
    task_provider_reply_review: Optional[str] = "anthropic"
    task_provider_planning: Optional[str] = "openai"

    # --- Agent safety limits ----------------------------------------------
    max_agent_iterations: int = 10
    max_tool_calls: int = 20
    max_emails_per_run: int = 50
    max_retries: int = 2
    agent_timeout_seconds: int = 60

    # --- Email provider ------------------------------------------------------
    email_provider: str = "local"  # "local" or "gmail"

    # --- Gmail OAuth2 -------------------------------------------------------
    google_client_id: Optional[str] = None
    google_client_secret: Optional[str] = None
    google_redirect_uri: str = "http://127.0.0.1:8000/api/gmail/oauth2callback"

    # ------------------------------------------------------------------
    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    def provider_configured(self, provider: str) -> bool:
        """Return True if the given provider has an API key configured."""
        mapping = {
            "openai": self.openai_api_key,
            "anthropic": self.anthropic_api_key,
            "gemini": self.gemini_api_key,
        }
        value = mapping.get(provider)
        return bool(value and value.strip())

    def gmail_oauth_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    def masked_status(self) -> dict:
        """Safe, non-secret provider configuration status for the API/UI."""
        return {
            "openai": {"configured": self.provider_configured("openai"), "model": self.openai_model},
            "anthropic": {"configured": self.provider_configured("anthropic"), "model": self.anthropic_model},
            "gemini": {"configured": self.provider_configured("gemini"), "model": self.gemini_model},
        }


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton. Use `get_settings()` everywhere."""
    return Settings()


# Ensure the data directory exists for the default SQLite database.
os.makedirs("data", exist_ok=True)
