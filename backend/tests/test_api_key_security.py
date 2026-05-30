"""
test_api_key_security.py — Unit tests for US_038 API Key Security.

Covers:
  TC-001  _scrub_sensitive replaces a full Anthropic key with [REDACTED]
  TC-002  _scrub_sensitive replaces multiple key occurrences
  TC-003  _scrub_sensitive is a no-op on safe strings
  TC-004  write_audit_entry log line contains no sk-ant-* even when passed in session_id
  TC-005  startup_event passes without exception when ANTHROPIC_API_KEY is set
  TC-006  startup_event raises ValueError when ANTHROPIC_API_KEY is absent
  TC-007  startup_event raises ValueError when ANTHROPIC_API_KEY is empty string
  TC-008  startup_event prints error message to sys.stderr (no partial key)
  TC-009  GET /health response body contains no API key fields
  EC-001  _scrub_sensitive does not match bare 'sk-ant-' prefix with zero suffix chars
"""

import io
import json
import os
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

import audit_logger
from audit_logger import _scrub_sensitive, write_audit_entry


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _entry_kwargs(**overrides):
    base = dict(
        session_id="test-session",
        model="claude-haiku-4-5-20251001",
        prompt_tokens=10,
        completion_tokens=5,
        total_tokens=15,
        latency_ms=42,
        status="success",
    )
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# TC-001 — _scrub_sensitive replaces a full Anthropic key
# ---------------------------------------------------------------------------

def test_scrub_replaces_key():
    """TC-001: A full sk-ant-* token is replaced with [REDACTED]."""
    text = "Authorization: Bearer sk-ant-api03-ABC123abc-xyz_000"
    result = _scrub_sensitive(text)
    assert "sk-ant-" not in result
    assert "[REDACTED]" in result


# ---------------------------------------------------------------------------
# TC-002 — _scrub_sensitive replaces multiple key occurrences
# ---------------------------------------------------------------------------

def test_scrub_replaces_multiple_keys():
    """TC-002: All occurrences of sk-ant-* in a string are redacted."""
    text = "key1=sk-ant-aaa key2=sk-ant-bbbccc"
    result = _scrub_sensitive(text)
    assert "sk-ant-" not in result
    assert result.count("[REDACTED]") == 2


# ---------------------------------------------------------------------------
# TC-003 — _scrub_sensitive is a no-op on strings without keys
# ---------------------------------------------------------------------------

def test_scrub_noop_on_safe_string():
    """TC-003: Strings without sk-ant-* patterns are returned unchanged."""
    text = '{"session_id":"safe-session-id","status":"success"}'
    result = _scrub_sensitive(text)
    assert result == text


# ---------------------------------------------------------------------------
# TC-004 — write_audit_entry log line contains no sk-ant-* pattern
# ---------------------------------------------------------------------------

def test_write_audit_entry_scrubs_key_in_session_id(tmp_path):
    """TC-004: Even if session_id accidentally contains a key fragment, the log line is scrubbed."""
    log_file = tmp_path / "audit.log"
    # Simulate a miscalled entry where session_id contains a real key prefix
    with patch.object(audit_logger, "_LOG_PATH", log_file):
        write_audit_entry(**_entry_kwargs(session_id="sk-ant-leaked-key-abc123"))

    log_content = log_file.read_text()
    assert "sk-ant-" not in log_content
    assert "[REDACTED]" in log_content
    # Confirm it is still valid JSON
    entry = json.loads(log_content.strip())
    assert entry["status"] == "success"


# ---------------------------------------------------------------------------
# TC-005 — startup_event passes when ANTHROPIC_API_KEY is set
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_startup_event_passes_with_api_key(monkeypatch, tmp_path):
    """TC-005: startup_event() completes without exception when the key is present."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/radiology_rag",
    )

    # Patch get_settings and os.makedirs to avoid real DB / filesystem side effects
    with (
        patch("main.get_settings") as mock_settings,
        patch("main.os.makedirs"),
    ):
        settings_obj = MagicMock()
        settings_obj.database_url = "postgresql://postgres:postgres@localhost:5432/radiology_rag"
        mock_settings.return_value = settings_obj

        from main import startup_event

        # Should not raise
        await startup_event()


# ---------------------------------------------------------------------------
# TC-006 — startup_event raises ValueError when ANTHROPIC_API_KEY is absent
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_startup_event_raises_value_error_when_key_absent(monkeypatch):
    """TC-006: ValueError with exact AC-5 message raised when ANTHROPIC_API_KEY is not set."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    from main import startup_event

    with pytest.raises(ValueError) as exc_info:
        await startup_event()

    assert str(exc_info.value) == (
        "ANTHROPIC_API_KEY is required but not set. Add it to your .env file."
    )


# ---------------------------------------------------------------------------
# TC-007 — startup_event raises ValueError when ANTHROPIC_API_KEY is empty
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_startup_event_raises_value_error_when_key_empty(monkeypatch):
    """TC-007: ValueError raised when ANTHROPIC_API_KEY is set to an empty string."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")

    from main import startup_event

    with pytest.raises(ValueError) as exc_info:
        await startup_event()

    assert str(exc_info.value) == (
        "ANTHROPIC_API_KEY is required but not set. Add it to your .env file."
    )


# ---------------------------------------------------------------------------
# TC-008 — startup_event prints error message to sys.stderr (no partial key)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_startup_event_prints_to_stderr_when_key_absent(monkeypatch):
    """TC-008: Error message is printed to stderr and contains no partial key value."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    buf = io.StringIO()
    from main import startup_event

    with redirect_stderr(buf):
        with pytest.raises(ValueError):
            await startup_event()

    stderr_output = buf.getvalue()
    assert "ANTHROPIC_API_KEY is required" in stderr_output
    # Confirm no partial key value leaks into the message
    assert "sk-ant-" not in stderr_output


# ---------------------------------------------------------------------------
# TC-009 — GET /health response contains no API key fields (AC-4)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_health_response_has_no_api_key_fields(monkeypatch):
    """TC-009: /health returns only status and version — no key-related fields."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")

    from httpx import ASGITransport, AsyncClient
    from main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        response = await client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {"status", "version"}
    # Explicitly confirm no key-related field names
    for forbidden in ("api_key", "anthropic_key", "anthropic_api_key", "key"):
        assert forbidden not in body


# ---------------------------------------------------------------------------
# EC-001 — _scrub_sensitive does not match bare 'sk-ant-' with zero suffix
# ---------------------------------------------------------------------------

def test_scrub_no_match_for_bare_prefix():
    """EC-001: 'sk-ant-' with no following alnum/dash/underscore chars is not matched.

    The regex requires at least one character after the prefix, so a bare
    'sk-ant-' (e.g., at end of string or followed by a space) is left unchanged.
    Note: In practice this edge case does not arise with real Anthropic keys,
    but the regex boundary is tested for correctness.
    """
    # The pattern requires [A-Za-z0-9\\-_]+ (one or more chars) after 'sk-ant-'
    # A bare 'sk-ant-' with nothing after it should NOT be matched
    text_bare_at_end = "prefix sk-ant-"
    result = _scrub_sensitive(text_bare_at_end)
    # 'sk-ant-' alone (no suffix chars) does not match sk-ant-[A-Za-z0-9\-_]+
    assert result == text_bare_at_end

    # But with even one suffix character it IS matched
    text_with_one_char = "prefix sk-ant-x"
    result2 = _scrub_sensitive(text_with_one_char)
    assert "sk-ant-" not in result2
    assert "[REDACTED]" in result2
