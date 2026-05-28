"""
conftest.py — Shared pytest fixtures for the Radiology RAG backend test suite.
"""

import os

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


@pytest_asyncio.fixture
async def client():
    """
    Provides an httpx AsyncClient wired to the FastAPI ASGI app.
    Tests run in-process without a live server or database connection.
    """
    # Ensure ANTHROPIC_API_KEY is set so startup_event does not warn
    os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-placeholder")

    # Import here (after env setup) so startup_event sees the test key
    from main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac
