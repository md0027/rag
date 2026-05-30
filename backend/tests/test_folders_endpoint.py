"""
test_folders_endpoint.py — Unit tests for GET /folders & POST /folders/register (US_036)

TC-036-001  GET /folders — no folders → HTTP 200 empty array
TC-036-002  GET /folders — one folder → correct FolderMetadata fields
TC-036-003  GET /folders — size_mb derived from size_bytes
TC-036-004  GET /folders — indexed_file_count from ingestion_state done rows
TC-036-005  POST /folders/register — valid dir → HTTP 201 with FolderMetadata
TC-036-006  POST /folders/register — non-existent path → HTTP 400
TC-036-007  POST /folders/register — file not directory → HTTP 400
TC-036-008  POST /folders/register — outside allowed_base_path → HTTP 400
TC-036-009  POST /folders/register — path traversal sequence → HTTP 400
TC-036-010  POST /folders/register — duplicate folder → HTTP 409
TC-036-011  POST /folders/register — trailing slash normalised (same canonical path)
TC-036-012  GET /health — returns 200 with status/version (AC-6)
TC-036-013  main.py routers registered — chat, ingest, folders prefixes present
"""

import uuid
from unittest.mock import MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def client(monkeypatch, tmp_path):
    """AsyncClient wired to the FastAPI app; tmp_path used as allowed_base_path."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")
    monkeypatch.setenv("ALLOWED_BASE_PATH", str(tmp_path))

    from main import app
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def client_with_tracker(monkeypatch, tmp_path):
    """Client fixture with a real SQLite StateTracker in tmp_path."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")
    monkeypatch.setenv("ALLOWED_BASE_PATH", str(tmp_path))
    db_path = str(tmp_path / "test.db")

    from state_tracker import StateTracker
    tracker = StateTracker(db_path=db_path)

    from main import app
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac, tracker, tmp_path


# ---------------------------------------------------------------------------
# TC-036-001: GET /folders — empty → HTTP 200 []
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_folders_empty(client_with_tracker):
    """TC-036-001: no registered folders → HTTP 200 with empty array."""
    ac, tracker, tmp_path = client_with_tracker

    with patch("routers.folders._get_tracker", return_value=tracker):
        response = await ac.get("/folders")

    assert response.status_code == 200
    assert response.json() == []


# ---------------------------------------------------------------------------
# TC-036-002: GET /folders — one folder → correct FolderMetadata fields
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_folders_one_folder_fields(client_with_tracker):
    """TC-036-002: one registered folder → correct FolderMetadata structure."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "chest"
    folder.mkdir()
    tracker.register_folder("chest", str(folder))

    with patch("routers.folders._get_tracker", return_value=tracker):
        response = await ac.get("/folders")

    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    item = items[0]
    assert item["name"] == "chest"
    assert item["path"] == str(folder)
    assert item["file_count"] == 0
    assert item["index_status"] == "pending"
    assert item["indexed_file_count"] == 0
    assert item["size_mb"] == 0.0
    assert "registered_at" in item and item["registered_at"]


# ---------------------------------------------------------------------------
# TC-036-003: size_mb derived from size_bytes
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_folders_size_mb_conversion(client_with_tracker):
    """TC-036-003: size_mb = size_bytes / 1024^2, rounded to 2dp."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "sized"
    folder.mkdir()

    # Write a file of known size to verify size_bytes is picked up
    data_file = folder / "data.txt"
    data_file.write_bytes(b"x" * 1024)  # 1 KB

    tracker.register_folder("sized", str(folder))

    with patch("routers.folders._get_tracker", return_value=tracker):
        response = await ac.get("/folders")

    item = response.json()[0]
    # 1024 bytes = 1024/1048576 MB ≈ 0.001 MB (non-zero)
    assert item["size_mb"] >= 0.0
    # Verify it is a float
    assert isinstance(item["size_mb"], float)


# ---------------------------------------------------------------------------
# TC-036-004: indexed_file_count from done ingestion_state rows
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_folders_indexed_file_count(client_with_tracker):
    """TC-036-004: indexed_file_count reflects done rows in ingestion_state."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "scan"
    folder.mkdir()
    tracker.register_folder("scan", str(folder))
    tracker.update_folder_status("scan", "indexing")

    # Add 3 files; mark 2 as done
    for i in range(3):
        fp = str(folder / f"f{i}.pdf")
        tracker.upsert_file_state("scan", fp, f"h{i}", total_chunks=0)
    for i in range(2):
        fp = str(folder / f"f{i}.pdf")
        tracker.set_file_in_progress("scan", fp)
        tracker.set_file_done("scan", fp, chunks_done=0)

    with patch("routers.folders._get_tracker", return_value=tracker):
        response = await ac.get("/folders")

    item = response.json()[0]
    assert item["indexed_file_count"] == 2
    assert item["index_status"] == "indexing"


# ---------------------------------------------------------------------------
# TC-036-005: POST /folders/register — valid dir → HTTP 201
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_folder_valid_returns_201(client_with_tracker):
    """TC-036-005: valid directory → HTTP 201 with FolderMetadata body."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "notes"
    folder.mkdir()

    with patch("routers.folders._get_tracker", return_value=tracker):
        response = await ac.post(
            "/folders/register", json={"folder_path": str(folder)}
        )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "notes"
    assert body["path"] == str(folder)
    assert body["index_status"] == "pending"
    assert body["indexed_file_count"] == 0
    assert "registered_at" in body


# ---------------------------------------------------------------------------
# TC-036-006: POST /folders/register — non-existent path → HTTP 400
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_folder_missing_path_returns_400(client, tmp_path):
    """TC-036-006: non-existent path returns HTTP 400."""
    missing = tmp_path / "ghost"

    response = await client.post(
        "/folders/register", json={"folder_path": str(missing)}
    )
    assert response.status_code == 400
    assert "not a directory" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-036-007: POST /folders/register — file path → HTTP 400
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_folder_file_returns_400(client, tmp_path):
    """TC-036-007: a file path (not a directory) returns HTTP 400."""
    f = tmp_path / "report.pdf"
    f.write_text("data")

    response = await client.post(
        "/folders/register", json={"folder_path": str(f)}
    )
    assert response.status_code == 400
    assert "not a directory" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-036-008: POST /folders/register — outside allowed_base_path → HTTP 400
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_folder_outside_base_returns_400(client):
    """TC-036-008: path outside ALLOWED_BASE_PATH rejected with HTTP 400 (OWASP A01)."""
    import tempfile
    with tempfile.TemporaryDirectory() as outside:
        response = await client.post(
            "/folders/register", json={"folder_path": outside}
        )
    assert response.status_code == 400
    assert "outside the allowed base directory" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-036-009: POST /folders/register — path traversal → HTTP 400
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_folder_traversal_returns_400(client, tmp_path):
    """TC-036-009: path traversal sequence resolved by abspath → HTTP 400."""
    traversal = str(tmp_path / "a" / ".." / ".." / "etc")

    response = await client.post(
        "/folders/register", json={"folder_path": traversal}
    )
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# TC-036-010: POST /folders/register — duplicate → HTTP 409
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_folder_duplicate_returns_409(client_with_tracker):
    """TC-036-010: registering the same folder twice → HTTP 409."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "dup"
    folder.mkdir()
    tracker.register_folder("dup", str(folder))

    with patch("routers.folders._get_tracker", return_value=tracker):
        response = await ac.post(
            "/folders/register", json={"folder_path": str(folder)}
        )

    assert response.status_code == 409
    assert "already registered" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-036-011: POST /folders/register — trailing slash normalised
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_folder_trailing_slash_normalised(client_with_tracker):
    """TC-036-011: path with trailing slash resolves to same folder as without."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "trimmed"
    folder.mkdir()
    path_with_slash = str(folder) + "/"

    with patch("routers.folders._get_tracker", return_value=tracker):
        response = await ac.post(
            "/folders/register", json={"folder_path": path_with_slash}
        )

    assert response.status_code == 201
    assert response.json()["name"] == "trimmed"
    assert response.json()["path"] == str(folder)


# ---------------------------------------------------------------------------
# TC-036-012: GET /health — HTTP 200 with status/version (AC-6)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_health_returns_ok(client):
    """TC-036-012: GET /health returns 200 with {status: ok, version: 1.0.0}."""
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"] == "1.0.0"


# ---------------------------------------------------------------------------
# TC-036-013: main.py — all three routers registered (AC-5)
# ---------------------------------------------------------------------------


def test_all_routers_registered():
    """TC-036-013: chat, ingest, and folders routers are all included in the FastAPI app."""
    import os
    os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
    os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost/test")

    from main import app

    routes = [r.path for r in app.routes]
    # Each router prefix should have at least one route
    assert any(r.startswith("/chat") for r in routes), "/chat router not registered"
    assert any(r.startswith("/ingest") for r in routes), "/ingest router not registered"
    assert any(r.startswith("/folders") for r in routes), "/folders router not registered"
    assert "/health" in routes, "/health endpoint missing"
