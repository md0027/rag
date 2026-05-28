"""
test_config.py — Unit tests for config.py (US_002 — FastAPI Backend Skeleton)

Covers:
  TC-001  Valid env loads Settings correctly
  TC-002  Missing ANTHROPIC_API_KEY raises ValidationError
  TC-003  Placeholder API key raises ValidationError
  TC-004  Missing DATABASE_URL raises ValidationError
  TC-005  Invalid DATABASE_URL scheme raises ValidationError
"""

import pytest
from pydantic import ValidationError


def _clear_cache():
    from config import get_settings
    get_settings.cache_clear()


# ── Helpers ───────────────────────────────────────────────────────────────────

VALID_ENV = {
    "ANTHROPIC_API_KEY": "sk-ant-real-key-abc123",
    "DATABASE_URL": "postgresql://postgres:postgres@localhost:5432/radiology_rag",
}


# ── TC-001 ────────────────────────────────────────────────────────────────────

def test_settings_loads_valid_env(monkeypatch):
    """TC-001: get_settings() returns Settings with correct field values when env is valid."""
    _clear_cache()
    for k, v in VALID_ENV.items():
        monkeypatch.setenv(k, v)

    from config import get_settings

    settings = get_settings()
    assert settings.anthropic_api_key == VALID_ENV["ANTHROPIC_API_KEY"]
    assert settings.database_url == VALID_ENV["DATABASE_URL"]
    _clear_cache()


# ── TC-002 ────────────────────────────────────────────────────────────────────

def test_missing_api_key_raises(monkeypatch):
    """TC-002: Missing ANTHROPIC_API_KEY raises ValidationError (fail-fast)."""
    _clear_cache()
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("DATABASE_URL", VALID_ENV["DATABASE_URL"])

    from config import Settings

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert "anthropic_api_key" in str(exc_info.value).lower()
    _clear_cache()


# ── TC-003 ────────────────────────────────────────────────────────────────────

def test_placeholder_api_key_raises(monkeypatch):
    """TC-003: Placeholder API key ('your-*') raises ValidationError."""
    _clear_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "your-anthropic-api-key-here")
    monkeypatch.setenv("DATABASE_URL", VALID_ENV["DATABASE_URL"])

    from config import Settings

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert "placeholder" in str(exc_info.value).lower()
    _clear_cache()


# ── TC-004 ────────────────────────────────────────────────────────────────────

def test_missing_database_url_raises(monkeypatch):
    """TC-004: Missing DATABASE_URL raises ValidationError (fail-fast)."""
    _clear_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", VALID_ENV["ANTHROPIC_API_KEY"])
    monkeypatch.delenv("DATABASE_URL", raising=False)

    from config import Settings

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert "database_url" in str(exc_info.value).lower()
    _clear_cache()


# ── TC-005 ────────────────────────────────────────────────────────────────────

def test_invalid_database_url_raises(monkeypatch):
    """TC-005: DATABASE_URL with non-postgresql scheme raises ValidationError."""
    _clear_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", VALID_ENV["ANTHROPIC_API_KEY"])
    monkeypatch.setenv("DATABASE_URL", "mysql://localhost/db")

    from config import Settings

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert "postgresql" in str(exc_info.value).lower()
    _clear_cache()
