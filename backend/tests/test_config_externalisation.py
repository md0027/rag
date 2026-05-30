"""
test_config_externalisation.py — Unit tests for US_025 config fields (AC-6).

Verifies that all eight AC-6 tunable parameters and the five provider-specific
fields are present in Settings with correct defaults and that int fields coerce
from string env vars (pydantic-settings behaviour).

Coverage:
  TC-CFG-001  chunk_size default is 512
  TC-CFG-002  overlap default is 50
  TC-CFG-003  top_k_text default is 5, top_k_images default is 3
  TC-CFG-004  model_name default matches claude-haiku-4-5-20251001
  TC-CFG-005  max_images default is 3
  TC-CFG-006  hnsw_m default is 16, hnsw_ef_construction default is 64
  TC-CFG-007  active_provider default is "claude"
  TC-CFG-008  ollama_base_url and ollama_model have correct defaults
  TC-CFG-009  gemini_api_key default is None, gemini_model has default
  TC-CFG-010  int fields coerce from string env vars (no ValidationError)
  TC-CFG-011  Invalid int string causes ValidationError at instantiation
"""

import os

import pytest
from pydantic import ValidationError

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_REQUIRED_ENV = {
    "ANTHROPIC_API_KEY": "sk-test-key",
    "DATABASE_URL": "postgresql://user:pass@localhost:5432/testdb",
}


def _make_settings(**env_overrides):
    """Instantiate Settings with required fields injected via env vars."""
    env = {**_REQUIRED_ENV, **env_overrides}
    # Patch os.environ selectively using monkeypatching
    # Settings reads from env at instantiation time
    old_env = {}
    for k, v in env.items():
        old_env[k] = os.environ.get(k)
        os.environ[k] = v
    try:
        from config import Settings
        # Bypass lru_cache by instantiating directly
        return Settings()
    finally:
        for k, old_v in old_env.items():
            if old_v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = old_v


# ---------------------------------------------------------------------------
# TC-CFG-001 — chunk_size default is 512
# ---------------------------------------------------------------------------


def test_chunk_size_default():
    """TC-CFG-001: Settings.chunk_size must default to 512."""
    settings = _make_settings()
    assert settings.chunk_size == 512


# ---------------------------------------------------------------------------
# TC-CFG-002 — overlap default is 50
# ---------------------------------------------------------------------------


def test_overlap_default():
    """TC-CFG-002: Settings.overlap must default to 50."""
    settings = _make_settings()
    assert settings.overlap == 50


# ---------------------------------------------------------------------------
# TC-CFG-003 — top_k_text and top_k_images defaults
# ---------------------------------------------------------------------------


def test_top_k_text_and_images_defaults():
    """TC-CFG-003: top_k_text defaults to 5 and top_k_images defaults to 3."""
    settings = _make_settings()
    assert settings.top_k_text == 5
    assert settings.top_k_images == 3


# ---------------------------------------------------------------------------
# TC-CFG-004 — model_name default
# ---------------------------------------------------------------------------


def test_model_name_default():
    """TC-CFG-004: Settings.model_name must default to claude-haiku-4-5-20251001."""
    settings = _make_settings()
    assert settings.model_name == "claude-haiku-4-5-20251001"


# ---------------------------------------------------------------------------
# TC-CFG-005 — max_images default is 3
# ---------------------------------------------------------------------------


def test_max_images_default():
    """TC-CFG-005: Settings.max_images must default to 3."""
    settings = _make_settings()
    assert settings.max_images == 3


# ---------------------------------------------------------------------------
# TC-CFG-006 — hnsw_m and hnsw_ef_construction defaults
# ---------------------------------------------------------------------------


def test_hnsw_parameters_defaults():
    """TC-CFG-006: hnsw_m defaults to 16 and hnsw_ef_construction defaults to 64."""
    settings = _make_settings()
    assert settings.hnsw_m == 16
    assert settings.hnsw_ef_construction == 64


# ---------------------------------------------------------------------------
# TC-CFG-007 — active_provider default
# ---------------------------------------------------------------------------


def test_active_provider_default():
    """TC-CFG-007: Settings.active_provider must default to 'claude'."""
    settings = _make_settings()
    assert settings.active_provider == "claude"


# ---------------------------------------------------------------------------
# TC-CFG-008 — Ollama defaults
# ---------------------------------------------------------------------------


def test_ollama_defaults():
    """TC-CFG-008: ollama_base_url and ollama_model have correct defaults."""
    settings = _make_settings()
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.ollama_model == "llama3.2"


# ---------------------------------------------------------------------------
# TC-CFG-009 — Gemini defaults
# ---------------------------------------------------------------------------


def test_gemini_defaults():
    """TC-CFG-009: gemini_api_key defaults to None; gemini_model has a default."""
    settings = _make_settings()
    assert settings.gemini_api_key is None
    assert settings.gemini_model == "gemini-1.5-flash"


# ---------------------------------------------------------------------------
# TC-CFG-010 — int fields coerce from string env vars
# ---------------------------------------------------------------------------


def test_int_fields_coerce_from_strings():
    """TC-CFG-010: Pydantic coerces string env vars to int without ValidationError."""
    settings = _make_settings(
        CHUNK_SIZE="256",
        OVERLAP="25",
        TOP_K_TEXT="10",
        TOP_K_IMAGES="5",
        MAX_IMAGES="5",
        HNSW_M="32",
        HNSW_EF_CONSTRUCTION="128",
    )
    assert settings.chunk_size == 256
    assert settings.overlap == 25
    assert settings.top_k_text == 10
    assert settings.top_k_images == 5
    assert settings.max_images == 5
    assert settings.hnsw_m == 32
    assert settings.hnsw_ef_construction == 128


# ---------------------------------------------------------------------------
# TC-CFG-011 — Invalid int string causes ValidationError
# ---------------------------------------------------------------------------


def test_invalid_int_env_var_raises_validation_error():
    """TC-CFG-011: Non-numeric value for an int field → ValidationError at startup."""
    with pytest.raises(ValidationError):
        _make_settings(CHUNK_SIZE="abc")
