"""
test_audit_integration.py — Integration tests for ClaudeProvider audit logging,
caching assertion, and latency warnings (US_024).

Coverage:
  TC-006  _assert_caching_enabled passes for valid block
  TC-007  _assert_caching_enabled raises ConfigurationError for missing cache_control
  TC-008  _assert_caching_enabled raises for wrong cache_control value
  TC-009  _assert_caching_enabled passes for empty block list
  TC-010  generate() calls write_audit_entry with status="success"
  TC-011  generate() calls write_audit_entry with status="error" on SDK exception
  TC-012  generate() emits WARNING when latency > 5000ms
  TC-013  generate() emits no WARNING when latency ≤ 5000ms
  TC-014  stream() calls write_audit_entry with status="success" after clean stream
  TC-015  stream() calls write_audit_entry with status="error" on APIStatusError
  TC-016  stream() emits first-token WARNING when > 3000ms
  TC-017  stream() emits generation WARNING when full latency > 5000ms
"""

import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch, call

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import logging
import pytest
import anthropic

from claude_provider import ClaudeProvider, ConfigurationError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _fake_settings(max_output_tokens: int = 8192):
    return SimpleNamespace(
        anthropic_api_key="sk-ant-test",
        claude_model="claude-haiku-4-5-20251001",
        max_output_tokens=max_output_tokens,
        custom_system_prompt=None,
    )


def _make_provider() -> ClaudeProvider:
    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.anthropic.Anthropic"),
        patch("claude_provider.anthropic.AsyncAnthropic"),
    ):
        return ClaudeProvider()


def _closed_breaker():
    breaker = MagicMock()
    breaker.check_or_raise.return_value = None
    breaker.call.side_effect = lambda fn, *a, **kw: fn()
    return breaker


async def _async_iter(items):
    for item in items:
        yield item


def _make_stream_ctx(tokens=("hello",), final_usage=None):
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(return_value=ctx)
    ctx.__aexit__ = AsyncMock(return_value=False)
    ctx.text_stream = _async_iter(tokens)
    if final_usage is not None:
        ctx.get_final_message = AsyncMock(return_value=MagicMock(usage=final_usage))
    else:
        ctx.get_final_message = AsyncMock(side_effect=Exception("no usage"))
    return ctx


# ---------------------------------------------------------------------------
# TC-006 — _assert_caching_enabled passes for valid block
# ---------------------------------------------------------------------------


def test_assert_caching_enabled_passes_for_valid_block():
    """TC-006: Block with correct cache_control does not raise."""
    block = {"type": "text", "text": "hi", "cache_control": {"type": "ephemeral"}}
    ClaudeProvider._assert_caching_enabled([block])  # no exception


# ---------------------------------------------------------------------------
# TC-007 — _assert_caching_enabled raises for missing cache_control
# ---------------------------------------------------------------------------


def test_assert_caching_enabled_raises_for_missing_cache_control():
    """TC-007: Block without cache_control raises ConfigurationError with exact message."""
    block = {"type": "text", "text": "hi"}
    with pytest.raises(ConfigurationError, match="Prompt caching not configured"):
        ClaudeProvider._assert_caching_enabled([block])


# ---------------------------------------------------------------------------
# TC-008 — _assert_caching_enabled raises for wrong cache_control value
# ---------------------------------------------------------------------------


def test_assert_caching_enabled_raises_for_wrong_cache_control_value():
    """TC-008: Block with cache_control={'type': 'persistent'} raises ConfigurationError."""
    block = {"type": "text", "text": "hi", "cache_control": {"type": "persistent"}}
    with pytest.raises(ConfigurationError):
        ClaudeProvider._assert_caching_enabled([block])


# ---------------------------------------------------------------------------
# TC-009 — _assert_caching_enabled passes for empty list
# ---------------------------------------------------------------------------


def test_assert_caching_enabled_passes_for_empty_list():
    """TC-009: Empty block list — nothing to check, no exception raised."""
    ClaudeProvider._assert_caching_enabled([])  # no exception


# ---------------------------------------------------------------------------
# TC-010 — generate() calls write_audit_entry with status="success"
# ---------------------------------------------------------------------------


def test_generate_writes_success_audit_entry():
    """TC-010: write_audit_entry called once with status="success" on success."""
    provider = _make_provider()

    mock_usage = MagicMock(input_tokens=100, output_tokens=50)
    mock_response = MagicMock(content=[MagicMock(text="ans")], usage=mock_usage)
    breaker = _closed_breaker()
    breaker.call.side_effect = lambda fn, *a, **kw: mock_response

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=breaker),
        patch("claude_provider.write_audit_entry") as mock_audit,
        patch("claude_provider.time") as mock_time,
    ):
        mock_time.monotonic.side_effect = [0.0, 1.0]  # 1000ms latency
        provider.generate([{"role": "user", "content": "q"}], "system")

    mock_audit.assert_called_once()
    _, kwargs = mock_audit.call_args
    assert kwargs["status"] == "success"
    assert kwargs["prompt_tokens"] == 100
    assert kwargs["completion_tokens"] == 50
    assert kwargs["total_tokens"] == 150
    assert kwargs["latency_ms"] == 1000


# ---------------------------------------------------------------------------
# TC-011 — generate() writes status="error" on SDK exception
# ---------------------------------------------------------------------------


def test_generate_writes_error_audit_entry_on_exception():
    """TC-011: write_audit_entry called with status="error" when SDK raises."""
    provider = _make_provider()

    mock_resp = MagicMock(status_code=500, headers={}, text="err")
    api_err = anthropic.APIStatusError("500", response=mock_resp, body={})

    breaker = _closed_breaker()
    breaker.call.side_effect = api_err

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=breaker),
        patch("claude_provider.write_audit_entry") as mock_audit,
        patch("claude_provider.time") as mock_time,
    ):
        mock_time.monotonic.side_effect = [0.0, 0.5]
        with pytest.raises(anthropic.APIStatusError):
            provider.generate([{"role": "user", "content": "q"}], "system")

    mock_audit.assert_called_once()
    _, kwargs = mock_audit.call_args
    assert kwargs["status"] == "error"
    assert kwargs["prompt_tokens"] == 0


# ---------------------------------------------------------------------------
# TC-012 — generate() emits WARNING when latency > 5000ms
# ---------------------------------------------------------------------------


def test_generate_emits_warning_when_latency_exceeds_threshold(caplog):
    """TC-012: WARNING logged when generation takes > 5000ms."""
    provider = _make_provider()

    mock_usage = MagicMock(input_tokens=10, output_tokens=5)
    mock_response = MagicMock(content=[MagicMock(text="ans")], usage=mock_usage)
    breaker = _closed_breaker()
    breaker.call.side_effect = lambda fn, *a, **kw: mock_response

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=breaker),
        patch("claude_provider.write_audit_entry"),
        patch("claude_provider.time") as mock_time,
        caplog.at_level(logging.WARNING, logger="claude_provider"),
    ):
        mock_time.monotonic.side_effect = [0.0, 6.0]  # 6000ms
        provider.generate([{"role": "user", "content": "q"}], "system")

    assert any("5000ms" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# TC-013 — generate() emits no WARNING when latency ≤ 5000ms
# ---------------------------------------------------------------------------


def test_generate_no_warning_when_latency_within_threshold(caplog):
    """TC-013: No WARNING when latency is 2000ms (within threshold)."""
    provider = _make_provider()

    mock_usage = MagicMock(input_tokens=10, output_tokens=5)
    mock_response = MagicMock(content=[MagicMock(text="ans")], usage=mock_usage)
    breaker = _closed_breaker()
    breaker.call.side_effect = lambda fn, *a, **kw: mock_response

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=breaker),
        patch("claude_provider.write_audit_entry"),
        patch("claude_provider.time") as mock_time,
        caplog.at_level(logging.WARNING, logger="claude_provider"),
    ):
        mock_time.monotonic.side_effect = [0.0, 2.0]  # 2000ms
        provider.generate([{"role": "user", "content": "q"}], "system")

    assert not any("5000ms" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# TC-014 — stream() writes status="success" after clean stream
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_writes_success_audit_entry():
    """TC-014: write_audit_entry called with status="success" after clean completion."""
    provider = _make_provider()

    mock_usage = MagicMock(input_tokens=80, output_tokens=40)
    stream_ctx = _make_stream_ctx(tokens=["tok"], final_usage=mock_usage)
    provider._async_client.messages.stream.return_value = stream_ctx

    closed_breaker = _closed_breaker()

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=closed_breaker),
        patch("claude_provider.write_audit_entry") as mock_audit,
        patch("claude_provider.time") as mock_time,
    ):
        mock_time.monotonic.side_effect = [0.0, 0.5, 1.0]
        _ = [t async for t in provider.stream([{"role": "user", "content": "q"}], "system")]

    mock_audit.assert_called_once()
    _, kwargs = mock_audit.call_args
    assert kwargs["status"] == "success"
    assert kwargs["prompt_tokens"] == 80
    assert kwargs["completion_tokens"] == 40


# ---------------------------------------------------------------------------
# TC-015 — stream() writes status="error" on APIStatusError
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_writes_error_audit_entry_on_api_error():
    """TC-015: write_audit_entry called with status="error" when stream raises."""
    provider = _make_provider()

    mock_resp = MagicMock(status_code=500, headers={}, text="err")
    api_err = anthropic.APIStatusError("500", response=mock_resp, body={})
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(side_effect=api_err)
    ctx.__aexit__ = AsyncMock(return_value=False)
    provider._async_client.messages.stream.return_value = ctx

    closed_breaker = _closed_breaker()

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=closed_breaker),
        patch("claude_provider.write_audit_entry") as mock_audit,
        patch("claude_provider.time") as mock_time,
    ):
        mock_time.monotonic.side_effect = [0.0, 0.5]
        _ = [t async for t in provider.stream([{"role": "user", "content": "q"}], "system")]

    mock_audit.assert_called_once()
    _, kwargs = mock_audit.call_args
    assert kwargs["status"] == "error"


# ---------------------------------------------------------------------------
# TC-016 — stream() emits first-token WARNING when > 3000ms
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_emits_first_token_warning(caplog):
    """TC-016: WARNING with NFR-001 emitted when first token takes > 3000ms."""
    provider = _make_provider()

    stream_ctx = _make_stream_ctx(tokens=["tok"])
    provider._async_client.messages.stream.return_value = stream_ctx

    closed_breaker = _closed_breaker()

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=closed_breaker),
        patch("claude_provider.write_audit_entry"),
        patch("claude_provider.time") as mock_time,
        caplog.at_level(logging.WARNING, logger="claude_provider"),
    ):
        # t0=0, first_token check=4.0s, end=5.0s
        mock_time.monotonic.side_effect = [0.0, 4.0, 5.0]
        _ = [t async for t in provider.stream([{"role": "user", "content": "q"}], "system")]

    assert any("NFR-001" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# TC-017 — stream() emits generation WARNING when full latency > 5000ms
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_emits_generation_warning_when_full_latency_exceeds(caplog):
    """TC-017: WARNING with p95 threshold emitted when full stream > 5000ms."""
    provider = _make_provider()

    stream_ctx = _make_stream_ctx(tokens=["tok"])
    provider._async_client.messages.stream.return_value = stream_ctx

    closed_breaker = _closed_breaker()

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=closed_breaker),
        patch("claude_provider.write_audit_entry"),
        patch("claude_provider.time") as mock_time,
        caplog.at_level(logging.WARNING, logger="claude_provider"),
    ):
        # t0=0, first_token=0.5s (OK), end=6.0s (exceeds 5000ms)
        mock_time.monotonic.side_effect = [0.0, 0.5, 6.0]
        _ = [t async for t in provider.stream([{"role": "user", "content": "q"}], "system")]

    assert any("p95" in r.message for r in caplog.records)
