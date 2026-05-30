"""
test_ingest_endpoint.py — Unit tests for POST /ingest/folder & GET /ingest/status (US_035)

TC-035-001  Valid directory → HTTP 202 with job_id, folder, status="started"
TC-035-002  Folder path not a directory → HTTP 400
TC-035-003  Folder path does not exist → HTTP 400
TC-035-004  Path outside allowed_base_path → HTTP 400 (AC-6)
TC-035-005  Path traversal sequence → HTTP 400 (AC-6 OWASP)
TC-035-006  Duplicate active ingestion → HTTP 409
TC-035-007  GET /ingest/status with no registered folders → HTTP 200 empty list
TC-035-008  GET /ingest/status returns FolderProgressResponse per registered folder
TC-035-009  GET /ingest/status percent is null when files_total=0
TC-035-010  GET /ingest/status percent computed correctly when files ingested
TC-035-011  GET /ingest/status error_count and errors populated correctly
TC-035-012  Re-registering existing folder does not raise (FolderAlreadyRegisteredError suppressed)
TC-035-013  job_id in 202 response is a valid UUID4
TC-035-014  Background task clears active job on completion
"""

import threading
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
    """AsyncClient wired to the FastAPI app with a temp allowed_base_path."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")
    monkeypatch.setenv("ALLOWED_BASE_PATH", str(tmp_path))

    # Clear active jobs between tests
    import routers.ingest as ingest_mod
    with ingest_mod._jobs_lock:
        ingest_mod._active_jobs.clear()

    from main import app
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def client_with_tracker(monkeypatch, tmp_path):
    """Client fixture that also provides a real SQLite StateTracker."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")
    monkeypatch.setenv("ALLOWED_BASE_PATH", str(tmp_path))
    db_path = str(tmp_path / "test_state.db")
    monkeypatch.setenv("SQLITE_PATH", db_path)

    import routers.ingest as ingest_mod
    with ingest_mod._jobs_lock:
        ingest_mod._active_jobs.clear()

    from state_tracker import StateTracker
    tracker = StateTracker(db_path=db_path)

    from main import app
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac, tracker, tmp_path


# ---------------------------------------------------------------------------
# TC-035-001: valid directory → HTTP 202
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_ingest_folder_valid_returns_202(client, tmp_path):
    """TC-035-001: valid directory path returns HTTP 202 with job_id, folder, status."""
    folder = tmp_path / "notes"
    folder.mkdir()

    mock_tracker = MagicMock()
    mock_tracker.register_folder = MagicMock()

    with (
        patch("routers.ingest._run_ingestion"),
        patch("routers.ingest._get_tracker", return_value=mock_tracker),
    ):
        response = await client.post("/ingest/folder", json={"folder_path": str(folder)})

    assert response.status_code == 202
    body = response.json()
    assert "job_id" in body
    assert body["folder"] == "notes"
    assert body["status"] == "started"


# ---------------------------------------------------------------------------
# TC-035-002: path is a file → HTTP 400
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_ingest_folder_file_path_returns_400(client, tmp_path):
    """TC-035-002: submitting a file path instead of a directory → HTTP 400."""
    f = tmp_path / "report.pdf"
    f.write_text("content")

    response = await client.post("/ingest/folder", json={"folder_path": str(f)})
    assert response.status_code == 400
    assert "not a directory" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-035-003: path does not exist → HTTP 400
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_ingest_folder_missing_path_returns_400(client, tmp_path):
    """TC-035-003: non-existent folder path returns HTTP 400."""
    missing = tmp_path / "does_not_exist"

    response = await client.post("/ingest/folder", json={"folder_path": str(missing)})
    assert response.status_code == 400
    assert "not a directory" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-035-004: path outside allowed_base_path → HTTP 400 (AC-6)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_ingest_folder_outside_base_returns_400(client, tmp_path):
    """TC-035-004: path outside ALLOWED_BASE_PATH is rejected (OWASP A01)."""
    import tempfile
    with tempfile.TemporaryDirectory() as outside_dir:
        response = await client.post(
            "/ingest/folder", json={"folder_path": outside_dir}
        )
    assert response.status_code == 400
    assert "outside the allowed base directory" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-035-005: path traversal sequence → HTTP 400 (AC-6)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_ingest_folder_traversal_returns_400(client, tmp_path):
    """TC-035-005: path with ../ traversal sequence is rejected (OWASP A01)."""
    traversal = str(tmp_path / "notes" / ".." / ".." / "etc" / "passwd")

    response = await client.post("/ingest/folder", json={"folder_path": traversal})
    # os.path.abspath resolves ../ — result is outside allowed_base → HTTP 400
    assert response.status_code == 400


# ---------------------------------------------------------------------------
# TC-035-006: duplicate active job → HTTP 409 (AC-1)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_ingest_folder_duplicate_returns_409(client, tmp_path):
    """TC-035-006: second request while folder is already ingesting → HTTP 409."""
    folder = tmp_path / "radiology"
    folder.mkdir()

    import routers.ingest as ingest_mod
    with ingest_mod._jobs_lock:
        ingest_mod._active_jobs["radiology"] = str(uuid.uuid4())

    response = await client.post("/ingest/folder", json={"folder_path": str(folder)})
    assert response.status_code == 409
    assert "already in progress" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-035-007: GET /ingest/status with no folders → HTTP 200 empty list (AC-5)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_ingest_status_empty(client_with_tracker):
    """TC-035-007: no registered folders → HTTP 200 with empty array."""
    ac, tracker, tmp_path = client_with_tracker

    with patch("routers.ingest._get_tracker", return_value=tracker):
        response = await ac.get("/ingest/status")

    assert response.status_code == 200
    assert response.json() == []


# ---------------------------------------------------------------------------
# TC-035-008: GET /ingest/status returns FolderProgressResponse items (AC-3)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_ingest_status_registered_folder(client_with_tracker):
    """TC-035-008: registered folder appears in status response with correct structure."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "chest"
    folder.mkdir()
    tracker.register_folder("chest", str(folder))

    with patch("routers.ingest._get_tracker", return_value=tracker):
        response = await ac.get("/ingest/status")

    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    item = items[0]
    assert item["folder"] == "chest"
    assert item["status"] == "pending"
    assert item["files_done"] == 0
    assert item["files_total"] == 0
    assert item["percent"] is None
    assert item["eta_seconds"] is None
    assert item["error_count"] == 0
    assert item["errors"] == []


# ---------------------------------------------------------------------------
# TC-035-009: percent is null when files_total=0 (edge case)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_ingest_status_percent_null_when_no_files(client_with_tracker):
    """TC-035-009: folder registered but no ingestion_state rows → percent=null."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "empty"
    folder.mkdir()
    tracker.register_folder("empty", str(folder))

    with patch("routers.ingest._get_tracker", return_value=tracker):
        response = await ac.get("/ingest/status")

    assert response.json()[0]["percent"] is None


# ---------------------------------------------------------------------------
# TC-035-010: percent computed correctly from ingestion_state (AC-3)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_ingest_status_percent_computed(client_with_tracker):
    """TC-035-010: 2/4 files done → percent=50.0."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "scan"
    folder.mkdir()
    tracker.register_folder("scan", str(folder))
    tracker.update_folder_status("scan", "indexing")

    # Seed ingestion_state: 2 done, 2 pending
    for i in range(4):
        fp = str(folder / f"file{i}.pdf")
        tracker.upsert_file_state("scan", fp, f"hash{i}", total_chunks=0)
    done_files = [str(folder / f"file{i}.pdf") for i in range(2)]
    for fp in done_files:
        tracker.set_file_in_progress("scan", fp)
        tracker.set_file_done("scan", fp, chunks_done=0)

    with patch("routers.ingest._get_tracker", return_value=tracker):
        response = await ac.get("/ingest/status")

    item = response.json()[0]
    assert item["files_done"] == 2
    assert item["files_total"] == 4
    assert item["percent"] == 50.0


# ---------------------------------------------------------------------------
# TC-035-011: errors list populated from error rows (AC-3)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_ingest_status_errors_populated(client_with_tracker):
    """TC-035-011: error rows in ingestion_state appear in errors list."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "err_folder"
    folder.mkdir()
    tracker.register_folder("err_folder", str(folder))
    tracker.update_folder_status("err_folder", "error")

    fp = str(folder / "bad.pdf")
    tracker.upsert_file_state("err_folder", fp, "hashX", total_chunks=0)
    tracker.set_file_in_progress("err_folder", fp)
    tracker.set_file_error("err_folder", fp, error_message="Parse failed")

    with patch("routers.ingest._get_tracker", return_value=tracker):
        response = await ac.get("/ingest/status")

    item = response.json()[0]
    assert item["status"] == "error"
    assert item["error_count"] == 1
    assert len(item["errors"]) == 1
    assert item["errors"][0]["message"] == "Parse failed"
    assert "bad.pdf" in item["errors"][0]["file"]


# ---------------------------------------------------------------------------
# TC-035-012: re-registering existing folder does not raise
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_ingest_folder_rereregister_no_error(client_with_tracker):
    """TC-035-012: POST with an already-registered folder path succeeds (HTTP 202)."""
    ac, tracker, tmp_path = client_with_tracker
    folder = tmp_path / "repeat"
    folder.mkdir()
    tracker.register_folder("repeat", str(folder))

    with (
        patch("routers.ingest._get_tracker", return_value=tracker),
        patch("routers.ingest._run_ingestion"),
    ):
        response = await ac.post("/ingest/folder", json={"folder_path": str(folder)})

    assert response.status_code == 202


# ---------------------------------------------------------------------------
# TC-035-013: job_id in response is a valid UUID4
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_post_ingest_folder_returns_uuid_job_id(client, tmp_path):
    """TC-035-013: job_id field in HTTP 202 body is a valid UUID4 string."""
    folder = tmp_path / "uuid_test"
    folder.mkdir()

    mock_tracker = MagicMock()
    mock_tracker.register_folder = MagicMock()

    with (
        patch("routers.ingest._run_ingestion"),
        patch("routers.ingest._get_tracker", return_value=mock_tracker),
    ):
        response = await client.post("/ingest/folder", json={"folder_path": str(folder)})

    job_id = response.json()["job_id"]
    parsed = uuid.UUID(job_id)
    assert parsed.version == 4


# ---------------------------------------------------------------------------
# TC-035-014: background task removes folder from _active_jobs on completion
# ---------------------------------------------------------------------------


def test_run_ingestion_clears_active_jobs(tmp_path):
    """TC-035-014: _run_ingestion removes folder from _active_jobs in finally block."""
    import routers.ingest as ingest_mod

    folder = tmp_path / "cleartest"
    folder.mkdir()
    folder_name = "cleartest"
    job_id = str(uuid.uuid4())

    with ingest_mod._jobs_lock:
        ingest_mod._active_jobs[folder_name] = job_id

    mock_tracker = MagicMock()
    mock_tracker.update_folder_status = MagicMock()
    mock_tracker.get_ingestion_summary = MagicMock(return_value={
        "files_done": 0, "files_total": 0, "error_count": 0, "errors": []
    })

    with (
        patch("routers.ingest._get_tracker", return_value=mock_tracker),
        patch("routers.ingest.scan_folder", return_value=[]),
        patch("routers.ingest.make_file_ingestor", return_value=MagicMock()),
    ):
        ingest_mod._run_ingestion(str(folder), folder_name, job_id)

    with ingest_mod._jobs_lock:
        assert folder_name not in ingest_mod._active_jobs
