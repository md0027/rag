"""
test_backend_skeleton.py — Integration tests for router registration (US_002)

Covers:
  TC-006  POST /chat returns 501 (stub)
  TC-007  POST /ingest returns 501 (stub)
  TC-008  GET /folders returns 501 (stub)
  TC-009  GET /health still returns 200 (regression from US_001)
  TC-010  CORS allows http://localhost:5173
  TC-011  CORS rejects unknown origin
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


# ── Fixture ───────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client(monkeypatch):
    """AsyncClient wired to the FastAPI ASGI app with valid env vars."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key-abc123")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:postgres@localhost:5432/radiology_rag",
    )

    # Clear lru_cache so config re-reads the monkeypatched env
    from config import get_settings
    get_settings.cache_clear()

    from main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac

    get_settings.cache_clear()


# ── TC-006 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_chat_router_registered(client):
    """TC-006: POST /chat is registered and returns 501 Not Implemented."""
    response = await client.post("/chat")
    assert response.status_code == 501
    assert "US_034" in response.json()["detail"]


# ── TC-007 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_ingest_router_registered(client):
    """TC-007: POST /ingest is registered and returns 501 Not Implemented."""
    response = await client.post("/ingest")
    assert response.status_code == 501
    assert "US_035" in response.json()["detail"]


# ── TC-008 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_folders_router_registered(client):
    """TC-008: GET /folders is registered and returns 501 Not Implemented."""
    response = await client.get("/folders")
    assert response.status_code == 501
    assert "US_036" in response.json()["detail"]


# ── TC-009 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_regression(client):
    """TC-009: GET /health still returns 200 with correct body (US_001 regression)."""
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "1.0.0"}


# ── TC-010 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cors_allows_localhost_5173(client):
    """TC-010: CORS middleware echoes http://localhost:5173 as allowed origin."""
    response = await client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    acao = response.headers.get("access-control-allow-origin", "")
    assert acao == "http://localhost:5173"


# ── TC-011 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cors_rejects_unknown_origin(client):
    """TC-011: CORS middleware does NOT allow requests from untrusted origins (OWASP A05)."""
    response = await client.options(
        "/health",
        headers={
            "Origin": "http://attacker.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    acao = response.headers.get("access-control-allow-origin", "")
    assert "attacker.example.com" not in acao
