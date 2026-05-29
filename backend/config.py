"""
config.py — Application configuration for the Radiology RAG backend.

Uses pydantic-settings to load and validate environment variables from the .env file.
Raises a descriptive ValidationError on startup if required variables are missing,
preventing cryptic crashes downstream (US_002 edge case).
"""

import logging
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """All environment variables consumed by the backend.

    Required fields have no default and will raise ValidationError if absent.
    Optional fields carry safe defaults for local development.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Required ──────────────────────────────────────────────────────────────
    anthropic_api_key: str = Field(..., description="Anthropic API key for Claude access.")
    database_url: str = Field(
        ...,
        description="PostgreSQL DSN — postgresql://user:pass@host:port/dbname",
    )

    # ── Optional with defaults ─────────────────────────────────────────────────
    sqlite_path: str = Field(
        default="data/ingestion_state.db",
        description="Path for ingestion state SQLite database.",
    )
    claude_model: str = Field(
        default="claude-haiku-4-5-20251001",
        description="Claude model identifier used by ClaudeProvider.",
    )
    max_output_tokens: int = Field(
        default=8192,
        description=(
            "Hard ceiling on Claude response tokens (AC-4, US_023). "
            "Values above 8192 are silently clamped to 8192 at the call site."
        ),
    )
    custom_system_prompt: str | None = Field(
        default=None,
        description=(
            "Override the default system prompt. Must contain all four safety guardrail "
            "clauses; ConfigurationError is raised at startup if any clause is missing."
        ),
    )
    allowed_base_path: str = Field(
        default="/home",
        description="Root path allowed for folder registration (path-traversal guard).",
    )
    vite_api_url: str = Field(
        default="http://localhost:8000",
        description="Backend URL used by the Vite dev server.",
    )

    # ── Validators ────────────────────────────────────────────────────────────
    @field_validator("anthropic_api_key")
    @classmethod
    def anthropic_key_must_not_be_placeholder(cls, v: str) -> str:
        if v.lower().startswith("your-"):
            raise ValueError(
                "ANTHROPIC_API_KEY still contains the placeholder value. "
                "Replace it in your .env file with a real key."
            )
        return v

    @field_validator("database_url")
    @classmethod
    def database_url_must_be_postgresql(cls, v: str) -> str:
        if not v.startswith("postgresql://") and not v.startswith("postgres://"):
            raise ValueError(
                "DATABASE_URL must start with 'postgresql://' or 'postgres://'."
            )
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton Settings instance.

    Using lru_cache ensures .env is read once per process, not on every request.
    Call `get_settings.cache_clear()` in tests to reset between test cases.
    """
    try:
        return Settings()
    except Exception as exc:
        logger.critical(
            "Application configuration is invalid — cannot start. Details: %s", exc
        )
        raise
