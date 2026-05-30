"""
test_ollama_provider.py — Unit tests for OllamaProvider (US_025, AC-2).

Coverage:
  TP-OL-001  supports_vision() returns False
  TP-OL-002  generate() returns response text on 200
  TP-OL-003  generate() strips trailing slash from base URL
  TP-OL-004  generate() raises ValueError on 404 (model not found)
  TP-OL-005  generate() raises ConnectionError on httpx.ConnectError
  TP-OL-006  generate() propagates HTTPStatusError on non-404 HTTP errors
  TP-OL-007  stream() yields SSE data line then [DONE]
  TP-OL-008  generate() places system message first in the payload
  TP-OL-009  generate() extracts text from Anthropic list-of-blocks content
"""

import json
from typing import AsyncIterator
from unittest.mock import MagicMock, patch

import httpx
import pytest

# ---------------------------------------------------------------------------
# Helpers / Fixtures
# ---------------------------------------------------------------------------

_SETTINGS_DEFAULTS = dict(
    ollama_base_url="http://localhost:11434",
    ollama_model="llama3.2",
)


def _make_settings(**overrides):
    """Return a simple namespace standing in for a Settings object."""
    data = {**_SETTINGS_DEFAULTS, **overrides}
    obj = MagicMock()
    for k, v in data.items():
        setattr(obj, k, v)
    return obj


def _mock_response(status_code: int = 200, json_body: dict | None = None) -> MagicMock:
    """Return a mock httpx.Response."""
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.json.return_value = json_body or {"message": {"content": "test response"}}
    if status_code >= 400:
        resp.raise_for_status.side_effect = httpx.HTTPStatusError(
            message=f"HTTP {status_code}",
            request=MagicMock(),
            response=resp,
        )
    else:
        resp.raise_for_status.return_value = None
    return resp


# ---------------------------------------------------------------------------
# TP-OL-001 — supports_vision() returns False
# ---------------------------------------------------------------------------


def test_supports_vision_is_false():
    """TP-OL-001: OllamaProvider.supports_vision() must always return False (AC-2)."""
    with patch("ollama_provider.get_settings", return_value=_make_settings()):
        from ollama_provider import OllamaProvider

        provider = OllamaProvider()
    assert provider.supports_vision() is False


# ---------------------------------------------------------------------------
# TP-OL-002 — generate() returns response text on 200
# ---------------------------------------------------------------------------


def test_generate_returns_response_text():
    """TP-OL-002: Successful 200 response → generate() returns message content."""
    mock_resp = _mock_response(200, {"message": {"content": "radiology answer"}})

    with (
        patch("ollama_provider.get_settings", return_value=_make_settings()),
        patch("ollama_provider.httpx.post", return_value=mock_resp) as mock_post,
    ):
        from ollama_provider import OllamaProvider

        provider = OllamaProvider()
        result = provider.generate(
            messages=[{"role": "user", "content": "What is a pneumothorax?"}],
            system="You are a radiology assistant.",
        )

    assert result == "radiology answer"
    mock_post.assert_called_once()


# ---------------------------------------------------------------------------
# TP-OL-003 — generate() strips trailing slash from base URL
# ---------------------------------------------------------------------------


def test_generate_strips_trailing_slash_from_base_url():
    """TP-OL-003: Trailing slash on OLLAMA_BASE_URL must not produce double-slash."""
    mock_resp = _mock_response(200)

    with (
        patch(
            "ollama_provider.get_settings",
            return_value=_make_settings(ollama_base_url="http://localhost:11434/"),
        ),
        patch("ollama_provider.httpx.post", return_value=mock_resp) as mock_post,
    ):
        from ollama_provider import OllamaProvider

        provider = OllamaProvider()
        provider.generate(messages=[], system="sys")

    call_url = mock_post.call_args[0][0]
    assert "//" not in call_url.replace("http://", ""), (
        f"Double-slash detected in URL: {call_url}"
    )
    assert call_url.endswith("/api/chat")


# ---------------------------------------------------------------------------
# TP-OL-004 — generate() raises ValueError on 404
# ---------------------------------------------------------------------------


def test_generate_404_raises_value_error():
    """TP-OL-004: 404 from Ollama → ValueError('Ollama model not found: ...')."""
    mock_resp = _mock_response(404)
    mock_resp.raise_for_status.side_effect = None  # should not reach raise_for_status

    with (
        patch("ollama_provider.get_settings", return_value=_make_settings()),
        patch("ollama_provider.httpx.post", return_value=mock_resp),
    ):
        from ollama_provider import OllamaProvider

        provider = OllamaProvider()
        with pytest.raises(ValueError, match="Ollama model not found: llama3.2"):
            provider.generate(messages=[], system="sys")


# ---------------------------------------------------------------------------
# TP-OL-005 — generate() raises ConnectionError on ConnectError
# ---------------------------------------------------------------------------


def test_generate_connect_error_raises_connection_error():
    """TP-OL-005: httpx.ConnectError → ConnectionError with base URL in message."""
    with (
        patch("ollama_provider.get_settings", return_value=_make_settings()),
        patch(
            "ollama_provider.httpx.post",
            side_effect=httpx.ConnectError("connection refused"),
        ),
    ):
        from ollama_provider import OllamaProvider

        provider = OllamaProvider()
        with pytest.raises(ConnectionError, match="http://localhost:11434"):
            provider.generate(messages=[], system="sys")


# ---------------------------------------------------------------------------
# TP-OL-006 — generate() propagates HTTPStatusError on non-404 HTTP errors
# ---------------------------------------------------------------------------


def test_generate_non_404_http_error_raises():
    """TP-OL-006: 500 response → httpx.HTTPStatusError propagated from raise_for_status()."""
    mock_resp = _mock_response(500)

    with (
        patch("ollama_provider.get_settings", return_value=_make_settings()),
        patch("ollama_provider.httpx.post", return_value=mock_resp),
    ):
        from ollama_provider import OllamaProvider

        provider = OllamaProvider()
        with pytest.raises(httpx.HTTPStatusError):
            provider.generate(messages=[], system="sys")


# ---------------------------------------------------------------------------
# TP-OL-007 — stream() yields SSE data then [DONE]
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_yields_text_then_done():
    """TP-OL-007: stream() emits a data event then [DONE] sentinel."""
    mock_resp = _mock_response(200, {"message": {"content": "streamed text"}})

    with (
        patch("ollama_provider.get_settings", return_value=_make_settings()),
        patch("ollama_provider.httpx.post", return_value=mock_resp),
    ):
        from ollama_provider import OllamaProvider

        provider = OllamaProvider()
        chunks = []
        async for chunk in provider.stream(messages=[], system="sys"):
            chunks.append(chunk)

    assert len(chunks) == 2
    assert chunks[0].startswith("data: ")
    assert "streamed text" in chunks[0]
    assert chunks[1].strip() == "data: [DONE]"


# ---------------------------------------------------------------------------
# TP-OL-008 — generate() places system message first in payload
# ---------------------------------------------------------------------------


def test_generate_builds_system_message_first():
    """TP-OL-008: Ollama messages list must start with a system-role entry."""
    mock_resp = _mock_response(200)
    captured: list = []

    def fake_post(url, *, json, **kwargs):
        captured.append(json)
        return mock_resp

    with (
        patch("ollama_provider.get_settings", return_value=_make_settings()),
        patch("ollama_provider.httpx.post", side_effect=fake_post),
    ):
        from ollama_provider import OllamaProvider

        provider = OllamaProvider()
        provider.generate(
            messages=[{"role": "user", "content": "hello"}],
            system="system content",
        )

    payload = captured[0]
    assert payload["messages"][0] == {"role": "system", "content": "system content"}


# ---------------------------------------------------------------------------
# TP-OL-009 — generate() extracts text from list-of-blocks content
# ---------------------------------------------------------------------------


def test_generate_with_list_content_extracts_text():
    """TP-OL-009: Anthropic list-of-blocks content format → plain text extracted."""
    mock_resp = _mock_response(200)
    captured: list = []

    def fake_post(url, *, json, **kwargs):
        captured.append(json)
        return mock_resp

    list_content = [{"type": "text", "text": "What is PE?"}]
    with (
        patch("ollama_provider.get_settings", return_value=_make_settings()),
        patch("ollama_provider.httpx.post", side_effect=fake_post),
    ):
        from ollama_provider import OllamaProvider

        provider = OllamaProvider()
        provider.generate(
            messages=[{"role": "user", "content": list_content}],
            system="sys",
        )

    user_msg = captured[0]["messages"][1]  # index 0 is system
    assert user_msg["content"] == "What is PE?"
