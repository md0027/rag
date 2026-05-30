"""
test_sse_relay.py — Unit tests for stream_provider_response() (US_026, AC-3, AC-4).

Coverage:
  TS-SR-001  Relay yields all chunks from provider unchanged
  TS-SR-002  Relay yields each chunk individually (no buffering)
  TS-SR-003  Zero-length chunk is passed through unchanged
  TS-SR-004  Provider raises mid-stream → error SSE event then [DONE]
  TS-SR-005  Error event data body is valid JSON with "error" key
  TS-SR-006  Relay works with any BaseProvider subclass (polymorphism)
"""

import json
from typing import AsyncGenerator

import pytest

from base_provider import BaseProvider
from sse_relay import stream_provider_response


# ---------------------------------------------------------------------------
# Helpers — minimal BaseProvider subclass for testing
# ---------------------------------------------------------------------------


def _make_dummy_provider(chunks: list[str], raise_after: int | None = None):
    """Return a DummyProvider whose stream() yields the given chunks.

    If raise_after is set, raises RuntimeError after that many chunks.
    """

    class DummyProvider(BaseProvider):
        def generate(self, messages, system, *, session_id=None):
            return "".join(chunks)

        async def stream(
            self, messages, system, *, session_id=None
        ) -> AsyncGenerator[str, None]:
            for i, chunk in enumerate(chunks):
                if raise_after is not None and i >= raise_after:
                    raise RuntimeError("provider error")
                yield chunk

        def supports_vision(self):
            return False

    return DummyProvider()


# ---------------------------------------------------------------------------
# TS-SR-001 — Relay yields all provider chunks unchanged
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_relay_yields_all_provider_chunks():
    """TS-SR-001: All chunks from provider.stream() are forwarded by the relay."""
    expected = ["data: token1\n\n", "data: token2\n\n", "data: [DONE]\n\n"]
    provider = _make_dummy_provider(expected)

    received = []
    async for chunk in stream_provider_response(provider, [], "sys"):
        received.append(chunk)

    assert received == expected


# ---------------------------------------------------------------------------
# TS-SR-002 — Relay yields each chunk individually (no buffering)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_relay_yields_chunks_one_at_a_time():
    """TS-SR-002: Each provider chunk produces exactly one relay yield (no accumulation)."""
    provider = _make_dummy_provider(
        ["data: a\n\n", "data: b\n\n", "data: [DONE]\n\n"]
    )

    yield_count = 0
    async for _ in stream_provider_response(provider, [], "sys"):
        yield_count += 1

    assert yield_count == 3


# ---------------------------------------------------------------------------
# TS-SR-003 — Zero-length chunk is passed through unchanged
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_relay_passes_through_empty_chunk():
    """TS-SR-003: Empty string chunk from provider is yielded as-is (valid SSE)."""
    provider = _make_dummy_provider(["", "data: [DONE]\n\n"])

    received = []
    async for chunk in stream_provider_response(provider, [], "sys"):
        received.append(chunk)

    assert received[0] == ""  # empty chunk forwarded unchanged


# ---------------------------------------------------------------------------
# TS-SR-004 — Provider raises mid-stream → error SSE event then [DONE]
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_relay_exception_yields_error_then_done():
    """TS-SR-004: RuntimeError during stream → error SSE event + [DONE] terminator."""
    # Provider yields 1 chunk then raises
    provider = _make_dummy_provider(
        ["data: ok\n\n", "data: next\n\n"], raise_after=1
    )

    received = []
    async for chunk in stream_provider_response(provider, [], "sys"):
        received.append(chunk)

    # First chunk arrives normally
    assert received[0] == "data: ok\n\n"
    # Error event is second
    assert "error" in received[1].lower() or "Stream interrupted" in received[1]
    # [DONE] terminates
    assert received[-1] == "data: [DONE]\n\n"


# ---------------------------------------------------------------------------
# TS-SR-005 — Error event data body is valid JSON with "error" key
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_relay_error_payload_is_valid_json():
    """TS-SR-005: The error SSE event body is parseable JSON containing 'error' key."""
    provider = _make_dummy_provider([], raise_after=0)

    received = []
    async for chunk in stream_provider_response(provider, [], "sys"):
        received.append(chunk)

    # First event should be the error SSE
    error_event = received[0]
    assert error_event.startswith("data: ")
    payload_str = error_event[len("data: "):].strip()
    payload = json.loads(payload_str)
    assert "error" in payload
    assert isinstance(payload["error"], str)


# ---------------------------------------------------------------------------
# TS-SR-006 — Relay works with any BaseProvider subclass (polymorphism / AC-3)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_relay_works_with_any_provider_subclass():
    """TS-SR-006: stream_provider_response() accepts any BaseProvider — no branching."""

    class AnotherProvider(BaseProvider):
        def generate(self, messages, system, *, session_id=None):
            return "answer"

        async def stream(self, messages, system, *, session_id=None):
            yield "data: hello\n\n"
            yield "data: [DONE]\n\n"

        def supports_vision(self):
            return True

    provider = AnotherProvider()
    received = []
    async for chunk in stream_provider_response(provider, [], "sys"):
        received.append(chunk)

    assert received == ["data: hello\n\n", "data: [DONE]\n\n"]
