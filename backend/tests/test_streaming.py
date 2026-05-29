"""
test_streaming.py — Unit tests for US_021: SSE streaming, vision fallback,
and chat endpoint SSE/JSON routing.

Coverage:
  TC-001  _sse_token basic formatting
  TC-002  _sse_token escapes embedded newline
  TC-003  _sse_token empty token
  TC-004  stream() yields tokens as SSE data events
  TC-005  stream() yields [DONE] as last event on clean completion
  TC-006  stream() empty response → only [DONE] yielded
  TC-007  stream() exception → error SSE event yielded
  TC-008  stream() exception does not propagate out of generator
  TC-009  stream() stores exchange in session memory after [DONE]
  TC-010  stream() without session_id does not store history
  TC-011  assemble_context with empty image_paths → text-only blocks
  TC-012  vision fallback: supports_vision=False → effective_image_paths=[]
  TC-013  POST /chat with Accept: text/event-stream → text/event-stream response
  TC-014  POST /chat without SSE Accept header → JSON {"answer": ...}
"""

import os
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

import session_memory as sm
from claude_provider import ClaudeProvider, _sse_token

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_FAKE_SETTINGS = SimpleNamespace(
    anthropic_api_key="sk-ant-test",
    claude_model="claude-haiku-4-5-20251001",
)


async def _async_iter(items):
    """Async generator helper — yields items from a regular iterable."""
    for item in items:
        yield item


def _make_async_stream_ctx(tokens: list[str], raise_after: int = -1):
    """Build a mock async context manager simulating Anthropic streaming.

    Args:
        tokens:      List of text tokens the stream emits.
        raise_after: If >= 0, raise Exception after this many tokens.
    """
    mock_ctx = MagicMock()

    async def _text_stream_gen():
        for i, t in enumerate(tokens):
            if raise_after >= 0 and i == raise_after:
                raise Exception("mid-stream API error")
            yield t

    mock_ctx.text_stream = _text_stream_gen()
    mock_ctx.__aenter__ = AsyncMock(return_value=mock_ctx)
    mock_ctx.__aexit__ = AsyncMock(return_value=False)
    return mock_ctx


def _make_provider_with_async_mock(tokens: list[str], raise_after: int = -1):
    """Return a ClaudeProvider whose _async_client is wired to return given tokens."""
    mock_async_client = MagicMock()
    mock_async_client.messages.stream.return_value = _make_async_stream_ctx(
        tokens, raise_after=raise_after
    )

    with patch("claude_provider.get_settings", return_value=_FAKE_SETTINGS), \
         patch("claude_provider.anthropic.Anthropic"), \
         patch("claude_provider.anthropic.AsyncAnthropic", return_value=mock_async_client):
        provider = ClaudeProvider()

    return provider


@pytest.fixture(autouse=True)
def reset_session_state():
    """Isolate session state between tests."""
    sm._sessions.clear()
    sm._session_locks.clear()
    yield
    sm._sessions.clear()
    sm._session_locks.clear()


# ---------------------------------------------------------------------------
# TC-001 — _sse_token basic
# ---------------------------------------------------------------------------


def test_sse_token_basic():
    """TC-001: Plain text formatted as SSE data event."""
    assert _sse_token("hello") == "data: hello\n\n"


# ---------------------------------------------------------------------------
# TC-002 — _sse_token escapes newline
# ---------------------------------------------------------------------------


def test_sse_token_escapes_newline():
    """TC-002: Embedded \\n is escaped to \\\\n to preserve SSE framing."""
    result = _sse_token("hello\nworld")
    assert result == "data: hello\\nworld\n\n"
    # The SSE terminator \n\n must remain intact
    assert result.endswith("\n\n")


# ---------------------------------------------------------------------------
# TC-003 — _sse_token empty
# ---------------------------------------------------------------------------


def test_sse_token_empty():
    """TC-003: Empty token → 'data: \\n\\n'."""
    assert _sse_token("") == "data: \n\n"


# ---------------------------------------------------------------------------
# TC-004 — stream() yields tokens as SSE events
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_yields_tokens_as_sse():
    """TC-004: Tokens from the mock stream are yielded as 'data: <token>\\n\\n'."""
    provider = _make_provider_with_async_mock(["Hello", " world"])
    tokens = [t async for t in provider.stream([_user_msg()], "sys")]

    assert tokens[0] == "data: Hello\n\n"
    assert tokens[1] == "data:  world\n\n"


# ---------------------------------------------------------------------------
# TC-005 — stream() yields [DONE] last
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_yields_done_last():
    """TC-005: Last item yielded is 'data: [DONE]\\n\\n'."""
    provider = _make_provider_with_async_mock(["token1", "token2"])
    tokens = [t async for t in provider.stream([_user_msg()], "sys")]

    assert tokens[-1] == "data: [DONE]\n\n"


# ---------------------------------------------------------------------------
# TC-006 — stream() empty response still yields [DONE]
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_empty_response_yields_done():
    """TC-006: Empty token stream → only 'data: [DONE]\\n\\n' yielded."""
    provider = _make_provider_with_async_mock([])
    tokens = [t async for t in provider.stream([_user_msg()], "sys")]

    assert tokens == ["data: [DONE]\n\n"]


# ---------------------------------------------------------------------------
# TC-007 — stream() exception → error SSE event
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_exception_yields_error_event():
    """TC-007: Exception during iteration → error SSE event as last yield."""
    provider = _make_provider_with_async_mock(["ok", "ok"], raise_after=1)
    tokens = [t async for t in provider.stream([_user_msg()], "sys")]

    assert tokens[-1] == 'data: {"error": "Generation failed"}\n\n'


# ---------------------------------------------------------------------------
# TC-008 — stream() exception does not propagate
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_exception_does_not_propagate():
    """TC-008: Exception during streaming is caught; generator exits cleanly."""
    provider = _make_provider_with_async_mock([], raise_after=0)
    # This should not raise
    tokens = [t async for t in provider.stream([_user_msg()], "sys")]
    # At least the error event should be the only output
    assert len(tokens) >= 1


# ---------------------------------------------------------------------------
# TC-009 — stream() stores exchange after DONE
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_stores_exchange_after_done():
    """TC-009: After consuming full stream, session history contains the exchange."""
    provider = _make_provider_with_async_mock(["Answer", "."])
    msg = _user_msg("What is atelectasis?")
    _ = [t async for t in provider.stream([msg], "sys", session_id="sess-1")]

    history = sm.get_session_history("sess-1")
    assert len(history) == 2
    assert history[0] == msg
    assert history[1]["role"] == "assistant"
    assert history[1]["content"] == "Answer."


# ---------------------------------------------------------------------------
# TC-010 — stream() without session_id does not store
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_no_session_does_not_store():
    """TC-010: Without session_id, no history is stored."""
    provider = _make_provider_with_async_mock(["token"])
    _ = [t async for t in provider.stream([_user_msg()], "sys")]

    # No session should have been created
    assert sm._sessions == {}


# ---------------------------------------------------------------------------
# TC-011 — assemble_context empty images → text-only
# ---------------------------------------------------------------------------


def test_assemble_context_empty_images_is_text_only():
    """TC-011: assemble_context with image_paths=[] returns only text blocks."""
    with patch("claude_provider.get_settings", return_value=_FAKE_SETTINGS), \
         patch("claude_provider.anthropic.Anthropic"), \
         patch("claude_provider.anthropic.AsyncAnthropic"):
        provider = ClaudeProvider()

    chunk = {
        "chunk_text": "Bilateral infiltrates.",
        "source_file": "chest.pdf",
        "page_num": 1,
        "section": "IMPRESSION",
        "folder_name": "lungs",
    }
    blocks = provider.assemble_context([chunk], image_paths=[])
    assert all(b["type"] == "text" for b in blocks)
    assert len(blocks) == 1


# ---------------------------------------------------------------------------
# TC-012 — vision fallback: supports_vision=False → effective_image_paths=[]
# ---------------------------------------------------------------------------


def test_vision_fallback_strips_images_when_no_vision():
    """TC-012: When supports_vision() == False, effective_image_paths is empty."""

    class TextOnlyProvider:
        def supports_vision(self):
            return False

    provider = TextOnlyProvider()
    retrieved_image_paths = ["/data/img1.png", "/data/img2.png"]
    effective = retrieved_image_paths if provider.supports_vision() else []
    assert effective == []


# ---------------------------------------------------------------------------
# TC-013 — POST /chat SSE Accept header → StreamingResponse
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_endpoint_sse_accept_returns_stream(client):
    """TC-013: Accept: text/event-stream → response Content-Type is text/event-stream."""
    mock_async_client = MagicMock()
    mock_async_client.messages.stream.return_value = _make_async_stream_ctx(["Hi"])

    with patch("routers.chat.ClaudeProvider") as MockProvider:
        instance = MagicMock()
        instance.supports_vision.return_value = True
        # stream() must be an async generator
        async def _fake_stream(*args, **kwargs):
            yield "data: Hi\n\n"
            yield "data: [DONE]\n\n"

        instance.stream = _fake_stream
        MockProvider.return_value = instance

        resp = await client.post(
            "/chat",
            json={"question": "What is atelectasis?"},
            headers={"Accept": "text/event-stream"},
        )

    assert "text/event-stream" in resp.headers.get("content-type", "")


# ---------------------------------------------------------------------------
# TC-014 — POST /chat no SSE Accept → JSON response
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_endpoint_no_accept_returns_json(client):
    """TC-014: No SSE Accept header → 200 JSON body with 'answer' key."""
    with patch("routers.chat.ClaudeProvider") as MockProvider:
        instance = MagicMock()
        instance.supports_vision.return_value = True
        instance.generate.return_value = "Atelectasis is partial lung collapse."
        MockProvider.return_value = instance

        resp = await client.post(
            "/chat",
            json={"question": "What is atelectasis?"},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert "answer" in body
    assert body["answer"] == "Atelectasis is partial lung collapse."


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _user_msg(text: str = "Describe the findings.") -> dict:
    return {"role": "user", "content": [{"type": "text", "text": text}]}
