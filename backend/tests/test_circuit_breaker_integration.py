"""
test_circuit_breaker_integration.py — Integration tests for ClaudeProvider with
circuit breaker, token budget, and image payload cap (US_023).

Coverage:
  TC-014  generate() uses min(config.max_output_tokens, 8192) when config < 8192
  TC-015  generate() caps at 8192 when config.max_output_tokens > 8192
  TC-016  stream() applies same token cap
  TC-017  assemble_context() with 5 images returns ≤3 image blocks
  TC-018  assemble_context() with 2 images returns all 2 image blocks
  TC-019  stream() with OPEN breaker yields SSE cooldown error + [DONE]
  TC-020  stream() calls record_success() on clean completion
  TC-021  stream() calls record_failure() on APIStatusError during streaming
"""

import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch, call

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
import anthropic
from fastapi import HTTPException

from claude_provider import ClaudeProvider
from circuit_breaker import CircuitBreaker, CircuitState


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


def _make_provider(max_output_tokens: int = 8192) -> ClaudeProvider:
    """Build a ClaudeProvider with all SDK clients and settings patched."""
    with (
        patch("claude_provider.get_settings", return_value=_fake_settings(max_output_tokens)),
        patch("claude_provider.anthropic.Anthropic"),
        patch("claude_provider.anthropic.AsyncAnthropic"),
    ):
        return ClaudeProvider()


def _mock_closed_breaker() -> MagicMock:
    """Return a mock breaker that behaves as CLOSED (check_or_raise does nothing)."""
    breaker = MagicMock(spec=CircuitBreaker)
    breaker.check_or_raise.return_value = None
    return breaker


def _mock_open_breaker(remaining: int = 15) -> MagicMock:
    """Return a mock breaker that is OPEN (check_or_raise raises HTTPException)."""
    breaker = MagicMock(spec=CircuitBreaker)
    breaker.check_or_raise.side_effect = HTTPException(
        status_code=503,
        detail=f"AI service temporarily unavailable. Please try again in {remaining}s.",
    )
    breaker.remaining_cooldown_secs.return_value = remaining
    return breaker


# Async iterator helper for streaming tests
async def _async_iter(items):
    for item in items:
        yield item


# Minimal AsyncMock context manager that streams text tokens
def _make_stream_ctx(tokens: list[str]):
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(return_value=ctx)
    ctx.__aexit__ = AsyncMock(return_value=False)
    ctx.text_stream = _async_iter(tokens)
    return ctx


# ---------------------------------------------------------------------------
# TC-014 — generate() uses min(config, 8192) when config < 8192
# ---------------------------------------------------------------------------


def test_generate_uses_config_max_tokens_when_below_ceiling():
    """TC-014: max_tokens=4096 when config.max_output_tokens=4096."""
    provider = _make_provider(max_output_tokens=4096)

    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="answer")]
    provider._client.messages.create.return_value = mock_response

    closed_breaker = _mock_closed_breaker()
    closed_breaker.call.side_effect = lambda fn, *a, **kw: fn()

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings(4096)),
        patch("claude_provider.get_circuit_breaker", return_value=closed_breaker),
    ):
        provider.generate([{"role": "user", "content": "hi"}], "system")

    # Extract max_tokens from the lambda that was passed to breaker.call
    # Instead, check via the captured call to messages.create
    _, kwargs = provider._client.messages.create.call_args
    assert kwargs["max_tokens"] == 4096


# ---------------------------------------------------------------------------
# TC-015 — generate() caps at 8192 when config > 8192
# ---------------------------------------------------------------------------


def test_generate_caps_max_tokens_at_8192():
    """TC-015: max_tokens=8192 even when config.max_output_tokens=16384."""
    provider = _make_provider(max_output_tokens=16384)

    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="answer")]
    provider._client.messages.create.return_value = mock_response

    closed_breaker = _mock_closed_breaker()
    closed_breaker.call.side_effect = lambda fn, *a, **kw: fn()

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings(16384)),
        patch("claude_provider.get_circuit_breaker", return_value=closed_breaker),
    ):
        provider.generate([{"role": "user", "content": "hi"}], "system")

    _, kwargs = provider._client.messages.create.call_args
    assert kwargs["max_tokens"] == 8192


# ---------------------------------------------------------------------------
# TC-016 — stream() applies same token cap
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_applies_token_cap():
    """TC-016: stream() passes max_tokens=2048 when config.max_output_tokens=2048."""
    provider = _make_provider(max_output_tokens=2048)

    stream_ctx = _make_stream_ctx(["hello"])
    provider._async_client.messages.stream.return_value = stream_ctx

    closed_breaker = _mock_closed_breaker()

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings(2048)),
        patch("claude_provider.get_circuit_breaker", return_value=closed_breaker),
    ):
        tokens = [t async for t in provider.stream([{"role": "user", "content": "hi"}], "system")]

    _, kwargs = provider._async_client.messages.stream.call_args
    assert kwargs["max_tokens"] == 2048
    assert any("[DONE]" in t for t in tokens)


# ---------------------------------------------------------------------------
# TC-017 — assemble_context() with 5 images returns ≤3 image blocks
# ---------------------------------------------------------------------------


def test_assemble_context_hard_caps_at_three_images():
    """TC-017: Only 3 image content blocks appear even when 5 paths are provided."""
    provider = _make_provider()

    dummy_block = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "abc"}}

    with patch.object(provider, "_encode_image", return_value=dummy_block):
        content = provider.assemble_context([], [f"img{i}.png" for i in range(5)])

    image_blocks = [b for b in content if b["type"] == "image"]
    assert len(image_blocks) == 3


# ---------------------------------------------------------------------------
# TC-018 — assemble_context() with 2 images returns 2 image blocks
# ---------------------------------------------------------------------------


def test_assemble_context_with_two_images_returns_two():
    """TC-018: With 2 image paths all 2 are encoded (cap is a ceiling, not a floor)."""
    provider = _make_provider()

    dummy_block = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "abc"}}

    with patch.object(provider, "_encode_image", return_value=dummy_block):
        content = provider.assemble_context([], ["img1.png", "img2.png"])

    image_blocks = [b for b in content if b["type"] == "image"]
    assert len(image_blocks) == 2


# ---------------------------------------------------------------------------
# TC-019 — stream() with OPEN breaker yields SSE cooldown error + [DONE]
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_open_breaker_yields_sse_cooldown_error():
    """TC-019: When circuit is OPEN, stream yields cooldown error then [DONE]."""
    provider = _make_provider()
    open_breaker = _mock_open_breaker(remaining=15)

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=open_breaker),
    ):
        tokens = [t async for t in provider.stream([{"role": "user", "content": "q"}], "system")]

    # Must contain exactly one error event and one [DONE]
    assert len(tokens) == 2
    assert '"error"' in tokens[0]
    assert "15s" in tokens[0]
    assert tokens[1] == "data: [DONE]\n\n"


# ---------------------------------------------------------------------------
# TC-020 — stream() calls record_success() on clean completion
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_records_success_on_clean_completion():
    """TC-020: record_success() is called on the breaker after clean stream."""
    provider = _make_provider()

    stream_ctx = _make_stream_ctx(["token"])
    provider._async_client.messages.stream.return_value = stream_ctx

    closed_breaker = _mock_closed_breaker()

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=closed_breaker),
    ):
        _ = [t async for t in provider.stream([{"role": "user", "content": "q"}], "system")]

    closed_breaker.record_success.assert_called_once()


# ---------------------------------------------------------------------------
# TC-021 — stream() calls record_failure() on APIStatusError during streaming
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_records_failure_on_api_status_error():
    """TC-021: record_failure() called with the APIStatusError when streaming fails."""
    provider = _make_provider()

    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.headers = {}
    mock_resp.text = "Server error"
    api_err = anthropic.APIStatusError("500", response=mock_resp, body={})

    # Make the stream context manager raise the error on entry
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(side_effect=api_err)
    ctx.__aexit__ = AsyncMock(return_value=False)
    provider._async_client.messages.stream.return_value = ctx

    closed_breaker = _mock_closed_breaker()

    with (
        patch("claude_provider.get_settings", return_value=_fake_settings()),
        patch("claude_provider.get_circuit_breaker", return_value=closed_breaker),
    ):
        tokens = [t async for t in provider.stream([{"role": "user", "content": "q"}], "system")]

    closed_breaker.record_failure.assert_called_once()
    recorded_exc = closed_breaker.record_failure.call_args[0][0]
    assert isinstance(recorded_exc, anthropic.APIStatusError)
    # Stream should yield an error event
    assert any('"error"' in t for t in tokens)
