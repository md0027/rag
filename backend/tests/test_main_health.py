"""
test_main_health.py — Unit tests for main.py (US_001 — Infrastructure Setup)

Covers:
  TC-001  Health endpoint returns 200 + correct body
  TC-002  Health endpoint returns application/json
  TC-003  Missing ANTHROPIC_API_KEY warns but does not raise
  TC-004  CORS rejects unknown origins (OWASP A05)
  TC-005  CORS allows the configured Vite dev-server origin
  TC-006  Unknown route returns 404
"""

import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client_with_key(monkeypatch):
    """Client with ANTHROPIC_API_KEY set (normal operation)."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-api-key")
    from main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def client_without_key(monkeypatch):
    """Client with ANTHROPIC_API_KEY unset (TC-003)."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac


# ── TC-001 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_returns_ok(client_with_key):
    """TC-001: GET /health returns HTTP 200 with {status, version}."""
    response = await client_with_key.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == "1.0.0"


# ── TC-002 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_content_type_json(client_with_key):
    """TC-002: /health response Content-Type is application/json."""
    response = await client_with_key.get("/health")
    assert "application/json" in response.headers.get("content-type", "")


# ── TC-003 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_missing_api_key_health_still_reachable(client_without_key):
    """TC-003: httpx ASGITransport does not trigger lifespan events, so GET /health
    is still reachable even without ANTHROPIC_API_KEY. The startup ValueError is
    tested directly via startup_event() in test_api_key_security.py (US_038 AC-5)."""
    response = await client_without_key.get("/health")
    assert response.status_code == 200


# ── TC-004 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cors_disallows_unknown_origin(client_with_key):
    """TC-004: CORS middleware must NOT echo back an untrusted origin (OWASP A05)."""
    response = await client_with_key.options(
        "/health",
        headers={
            "Origin": "http://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    acao_header = response.headers.get("access-control-allow-origin", "")
    assert "evil.example.com" not in acao_header


# ── TC-005 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cors_allows_vite_origin(client_with_key):
    """TC-005: CORS middleware must allow requests from http://localhost:5173 (Vite dev server)."""
    response = await client_with_key.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    acao_header = response.headers.get("access-control-allow-origin", "")
    assert acao_header == "http://localhost:5173"


# ── TC-006 ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_unknown_route_returns_404(client_with_key):
    """TC-006: A request to an undefined route returns HTTP 404."""
    response = await client_with_key.get("/nonexistent")
    assert response.status_code == 404
