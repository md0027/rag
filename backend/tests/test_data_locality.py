"""
test_data_locality.py — Unit tests for US_037: Local Data Storage & Network Isolation

Covers:
  TC-037-001  Valid internal DATABASE_URL accepted by Pydantic validator
  TC-037-002  amazonaws.com in DATABASE_URL raises ValidationError
  TC-037-003  azure.com in DATABASE_URL raises ValidationError
  TC-037-004  supabase.io in DATABASE_URL raises ValidationError
  TC-037-005  neon.tech in DATABASE_URL raises ValidationError
  TC-037-006  Cloud host matching is case-insensitive
  TC-037-007  startup_event raises RuntimeError on cloud DATABASE_URL
  TC-037-008  startup_event completes normally with internal DATABASE_URL
  TC-037-009  RuntimeError message matches spec exactly
  TC-037-010  image_extractor.py contains no cloud SDK imports (AC-1 static analysis)
  TC-037-011  postgres service in docker-compose.yml has no ports: directive (AC-2)
  TC-037-012  sqlite_path default is a local file path (AC-5)
  TC-037-013  _REMOTE_DB_HOSTS exports all required hostnames
"""

import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml
from pydantic import ValidationError

# ── Helpers ───────────────────────────────────────────────────────────────────

_REPO_ROOT = Path(__file__).resolve().parents[2]
_BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _clear_cache():
    from config import get_settings

    get_settings.cache_clear()


VALID_ENV = {
    "ANTHROPIC_API_KEY": "sk-ant-real-key-abc123",
    "DATABASE_URL": "postgresql://postgres:postgres@postgres:5432/radiology_rag",
}


# ── TC-037-001 ────────────────────────────────────────────────────────────────


def test_valid_internal_database_url_accepted(monkeypatch):
    """TC-037-001: Internal DATABASE_URL passes Pydantic validation (no regression)."""
    _clear_cache()
    for k, v in VALID_ENV.items():
        monkeypatch.setenv(k, v)

    from config import Settings

    settings = Settings()
    assert settings.database_url == VALID_ENV["DATABASE_URL"]
    _clear_cache()


# ── TC-037-002 ────────────────────────────────────────────────────────────────


def test_amazonaws_database_url_rejected(monkeypatch):
    """TC-037-002: DATABASE_URL containing amazonaws.com raises ValidationError."""
    _clear_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", VALID_ENV["ANTHROPIC_API_KEY"])
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:pass@mydb.us-east-1.rds.amazonaws.com:5432/radiology_rag",
    )

    from config import Settings

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert "amazonaws.com" in str(exc_info.value).lower()
    _clear_cache()


# ── TC-037-003 ────────────────────────────────────────────────────────────────


def test_azure_database_url_rejected(monkeypatch):
    """TC-037-003: DATABASE_URL containing azure.com raises ValidationError."""
    _clear_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", VALID_ENV["ANTHROPIC_API_KEY"])
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:pass@myserver.postgres.database.azure.com:5432/radiology_rag",
    )

    from config import Settings

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert "azure.com" in str(exc_info.value).lower()
    _clear_cache()


# ── TC-037-004 ────────────────────────────────────────────────────────────────


def test_supabase_database_url_rejected(monkeypatch):
    """TC-037-004: DATABASE_URL containing supabase.io raises ValidationError."""
    _clear_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", VALID_ENV["ANTHROPIC_API_KEY"])
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:pass@db.abcdefghijklmno.supabase.io:5432/postgres",
    )

    from config import Settings

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert "supabase.io" in str(exc_info.value).lower()
    _clear_cache()


# ── TC-037-005 ────────────────────────────────────────────────────────────────


def test_neon_tech_database_url_rejected(monkeypatch):
    """TC-037-005: DATABASE_URL containing neon.tech raises ValidationError."""
    _clear_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", VALID_ENV["ANTHROPIC_API_KEY"])
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:pass@ep-cool-name-123456.us-east-2.aws.neon.tech:5432/radiology_rag",
    )

    from config import Settings

    with pytest.raises(ValidationError) as exc_info:
        Settings()

    assert "neon.tech" in str(exc_info.value).lower()
    _clear_cache()


# ── TC-037-006 ────────────────────────────────────────────────────────────────


def test_cloud_host_check_is_case_insensitive(monkeypatch):
    """TC-037-006: Cloud host rejection is case-insensitive (AMAZONAWS.COM rejected)."""
    _clear_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", VALID_ENV["ANTHROPIC_API_KEY"])
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:pass@MYDB.AMAZONAWS.COM:5432/radiology_rag",
    )

    from config import Settings

    with pytest.raises(ValidationError):
        Settings()

    _clear_cache()


# ── TC-037-007 ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_startup_raises_runtime_error_on_cloud_database_url():
    """TC-037-007: startup_event raises RuntimeError when DATABASE_URL targets a cloud host."""
    mock_settings = MagicMock()
    mock_settings.database_url = (
        "postgresql://postgres:pass@mydb.us-east-1.rds.amazonaws.com:5432/radiology_rag"
    )

    from main import startup_event

    with patch("main.get_settings", return_value=mock_settings):
        with pytest.raises(RuntimeError):
            await startup_event()


# ── TC-037-008 ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_startup_succeeds_with_internal_database_url(tmp_path, monkeypatch):
    """TC-037-008: startup_event completes without exception for internal DATABASE_URL."""
    mock_settings = MagicMock()
    mock_settings.database_url = (
        "postgresql://postgres:postgres@postgres:5432/radiology_rag"
    )

    # Redirect makedirs to tmp_path so test does not write to project root
    original_makedirs = os.makedirs

    def _patched_makedirs(path, **kwargs):
        new_path = str(tmp_path / path.lstrip("/").lstrip("\\"))
        original_makedirs(new_path, **kwargs)

    monkeypatch.setattr(os, "makedirs", _patched_makedirs)

    from main import startup_event

    with patch("main.get_settings", return_value=mock_settings):
        await startup_event()  # must not raise


# ── TC-037-009 ────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_startup_runtime_error_message_matches_spec():
    """TC-037-009: RuntimeError message exactly matches spec (NFR-010 / AC-6)."""
    expected_message = (
        "DATABASE_URL points to a remote host \u2014 violates NFR-010 local data requirement"
    )
    mock_settings = MagicMock()
    mock_settings.database_url = (
        "postgresql://postgres:pass@db.project.supabase.io:5432/postgres"
    )

    from main import startup_event

    with patch("main.get_settings", return_value=mock_settings):
        with pytest.raises(RuntimeError) as exc_info:
            await startup_event()

    assert str(exc_info.value) == expected_message


# ── TC-037-010 ────────────────────────────────────────────────────────────────


def test_image_extractor_has_no_cloud_sdk_imports():
    """TC-037-010: image_extractor.py contains no cloud storage SDK imports (AC-1)."""
    extractor_path = _BACKEND_ROOT / "image_extractor.py"
    assert extractor_path.exists(), "image_extractor.py not found"

    source = extractor_path.read_text(encoding="utf-8")

    forbidden = [
        "boto3",
        "azure-storage-blob",
        "azure.storage",
        "google-cloud-storage",
        "google.cloud.storage",
        "httpx.put",
        "requests.put",
    ]
    for token in forbidden:
        assert token not in source, (
            f"Forbidden cloud SDK reference '{token}' found in image_extractor.py"
        )


# ── TC-037-011 ────────────────────────────────────────────────────────────────


def test_docker_compose_postgres_has_no_host_ports():
    """TC-037-011: docker-compose.yml postgres service does not expose ports to host (AC-2)."""
    compose_path = _REPO_ROOT / "docker-compose.yml"
    assert compose_path.exists(), "docker-compose.yml not found"

    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    postgres_service = compose.get("services", {}).get("postgres", {})

    assert "ports" not in postgres_service, (
        "postgres service must NOT have a 'ports:' directive — "
        "port 5432 must remain internal to Docker network only (AC-2 / NFR-011)"
    )


# ── TC-037-012 ────────────────────────────────────────────────────────────────


def test_sqlite_path_default_is_local_file(monkeypatch):
    """TC-037-012: sqlite_path default resolves to a local file path, not a URL or :memory: (AC-5)."""
    _clear_cache()
    for k, v in VALID_ENV.items():
        monkeypatch.setenv(k, v)

    from config import Settings

    settings = Settings()

    assert settings.sqlite_path != ":memory:"
    assert not settings.sqlite_path.startswith("http")
    assert not settings.sqlite_path.startswith("postgresql")
    # Must be a relative or absolute local path (contains 'data/')
    assert "data/" in settings.sqlite_path or settings.sqlite_path.startswith("/")
    _clear_cache()


# ── TC-037-013 ────────────────────────────────────────────────────────────────


def test_remote_db_hosts_contains_all_required_entries():
    """TC-037-013: _REMOTE_DB_HOSTS exports all four required cloud hostnames (AC-4 / AC-6)."""
    from config import _REMOTE_DB_HOSTS

    required = {"amazonaws.com", "azure.com", "supabase.io", "neon.tech"}
    assert required.issubset(set(_REMOTE_DB_HOSTS)), (
        f"_REMOTE_DB_HOSTS is missing entries. Expected at least {required}, got {set(_REMOTE_DB_HOSTS)}"
    )
