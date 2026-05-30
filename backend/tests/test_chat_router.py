"""
test_chat_router.py — Integration tests for POST /chat (US_026, AC-1, AC-5).

Uses the existing conftest ``client`` fixture (FastAPI ASGI in-process).
All provider calls are mocked; no real API keys or network calls are made.

Coverage:
  TS-CR-001  Unknown provider name → HTTP 400
  TS-CR-002  Invalid modality value → HTTP 422
  TS-CR-003  Extra field in request body → HTTP 422
  TS-CR-004  Missing required field → HTTP 422
  TS-CR-005  Valid body, non-SSE → JSON {"answer": "..."}
  TS-CR-006  Valid body, SSE Accept header → 200 text/event-stream
"""

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("ANTHROPIC_API_KEY", "sk-test")
os.environ.setdefault("DATABASE_URL", "postgresql://u:p@localhost/db")


@pytest_asyncio.fixture
async def client():
    """AsyncClient wired to the FastAPI ASGI app with env vars pre-set."""
    from main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_VALID_BODY = {"message": "What is PE?", "folders": ["chest"], "provider": "claude"}


def _make_mock_provider(answer: str = "test answer"):
    """Return a mock provider with generate() and stream() pre-configured."""
    provider = MagicMock()
    provider.generate.return_value = answer
    provider.supports_vision.return_value = True

    async def _stream(*args, **kwargs):
        yield f"data: {answer}\n\n"
        yield "data: [DONE]\n\n"

    provider.stream = _stream
    return provider


# ---------------------------------------------------------------------------
# TS-CR-001 — Unknown provider name → HTTP 400
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_chat_unknown_provider_returns_400(client):
    """TS-CR-001: provider='gpt4' is not in registry → HTTP 400 with detail."""
    body = {**_VALID_BODY, "provider": "gpt4"}
    resp = await client.post("/chat", json=body)

    assert resp.status_code == 400
    data = resp.json()
    assert "Unknown provider: gpt4" in data["detail"]


# ---------------------------------------------------------------------------
# TS-CR-002 — Invalid modality value → HTTP 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_chat_invalid_modality_returns_422(client):
    """TS-CR-002: modality='video' violates Literal constraint → HTTP 422."""
    body = {**_VALID_BODY, "modality": "video"}
    resp = await client.post("/chat", json=body)

    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# TS-CR-003 — Extra field in request body → HTTP 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_chat_extra_field_returns_422(client):
    """TS-CR-003: Extra field 'debug' in body → HTTP 422 (extra=forbid)."""
    body = {**_VALID_BODY, "debug": True}
    resp = await client.post("/chat", json=body)

    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# TS-CR-004 — Missing required field → HTTP 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_chat_missing_required_field_returns_422(client):
    """TS-CR-004: Body missing 'message' field → HTTP 422."""
    body = {"folders": ["chest"]}
    resp = await client.post("/chat", json=body)

    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# TS-CR-005 — Valid body, non-SSE → JSON {"answer": "..."}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_chat_non_sse_returns_json_answer(client):
    """TS-CR-005: Valid request without SSE Accept header → JSON {"answer": ...}."""
    mock_provider = _make_mock_provider("radiology answer")

    with patch("routers.chat.registry.get_provider", return_value=mock_provider):
        resp = await client.post("/chat", json=_VALID_BODY)

    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert data["answer"] == "radiology answer"


# ---------------------------------------------------------------------------
# TS-CR-006 — Valid body, SSE Accept header → 200 text/event-stream
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_chat_sse_returns_streaming_response(client):
    """TS-CR-006: SSE Accept header → 200 with text/event-stream content-type."""
    mock_provider = _make_mock_provider("token")

    with patch("routers.chat.registry.get_provider", return_value=mock_provider):
        resp = await client.post(
            "/chat",
            json=_VALID_BODY,
            headers={"Accept": "text/event-stream"},
        )

    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers.get("content-type", "")
