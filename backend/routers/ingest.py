"""
routers/ingest.py — Background Ingestion API (US_035).

Implements two endpoints:

  POST /ingest/folder
      Validates the submitted folder path (AC-1, AC-6), checks for an active
      ingestion job (HTTP 409), registers the folder in SQLite, dispatches a
      background ingestion task, and returns HTTP 202 with a job ID (AC-2).

  GET /ingest/status
      Returns per-folder progress as a list of ``FolderProgressResponse``
      objects read from the SQLite state tracker (AC-3, AC-4, AC-5).

OWASP AC-6: ``os.path.abspath()`` is applied to the incoming path before any
filesystem check.  Paths outside ``ALLOWED_BASE_PATH`` (from Settings) are
rejected with HTTP 400 to prevent path-traversal attacks.
"""

import logging
import os
import threading
import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException

import parallel_ingestor
from config import get_settings
from file_ingestor import make_file_ingestor
from folder_scanner import scan_folder
from schemas import (
    ErrorEntry,
    FolderProgressResponse,
    IngestJobResponse,
    IngestRequest,
)
from state_tracker import FolderAlreadyRegisteredError, StateTracker

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ingest", tags=["ingest"])

# ---------------------------------------------------------------------------
# Module-level active-job registry (thread-safe)
# ---------------------------------------------------------------------------

#: Maps folder_name → job_id for currently running ingestion jobs.
_active_jobs: dict[str, str] = {}
_jobs_lock = threading.Lock()


# ---------------------------------------------------------------------------
# StateTracker singleton factory
# ---------------------------------------------------------------------------


def _get_tracker() -> StateTracker:
    """Return a fresh ``StateTracker`` instance using the configured SQLite path."""
    return StateTracker(db_path=get_settings().sqlite_path)


# ---------------------------------------------------------------------------
# Background ingestion runner
# ---------------------------------------------------------------------------


def _run_ingestion(folder_path: str, folder_name: str, job_id: str) -> None:  # noqa: ARG001
    """Scan and ingest all files in *folder_path* (runs in a background thread).

    Uses :func:`file_ingestor.make_file_ingestor` with the production no-op
    stubs so SQLite state transitions (pending → in_progress → done | error)
    are correctly recorded even before the full pipeline callables are wired.
    Replace the default stubs with the real parse/embed/store callables when
    EP-001-II is fully integrated.

    Args:
        folder_path: Absolute validated path to the folder.
        folder_name: Leaf folder name (used as the SQLite primary key).
        job_id:      UUID4 identifier for this ingestion run (informational).
    """
    tracker = _get_tracker()
    try:
        tracker.update_folder_status(folder_name, "indexing")
        file_paths = scan_folder(folder_path)
        ingest_file = make_file_ingestor(tracker)
        for file_path in file_paths:
            try:
                ingest_file(file_path, folder_name)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "File ingestion error [folder=%s, file=%s]: %s",
                    folder_name,
                    file_path,
                    exc,
                )
        tracker.update_folder_status(folder_name, "indexed")
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Background ingestion failed [folder=%s]: %s", folder_name, exc, exc_info=True
        )
        try:
            tracker.update_folder_status(folder_name, "error")
        except Exception:  # noqa: BLE001
            pass
    finally:
        with _jobs_lock:
            _active_jobs.pop(folder_name, None)


# ---------------------------------------------------------------------------
# POST /ingest/folder — trigger background ingestion (AC-1, AC-2, AC-6)
# ---------------------------------------------------------------------------


@router.post("/folder", status_code=202, response_model=IngestJobResponse)
async def post_ingest_folder(
    request: IngestRequest,
    background_tasks: BackgroundTasks,
) -> IngestJobResponse:
    """Start background ingestion for a registered folder (US_035).

    Validates the folder path, rejects paths outside ``ALLOWED_BASE_PATH``
    (OWASP path-traversal guard), checks for an active duplicate job, registers
    the folder in SQLite, then dispatches the ingestion as a background task.

    Returns HTTP 202 immediately — the response is not delayed until ingestion
    completes (AC-2).

    Raises:
        HTTP 400: Path not found, not a directory, or outside allowed base.
        HTTP 409: Ingestion already in progress for this folder.
    """
    # AC-6: resolve canonical path first to defeat traversal sequences
    abs_path = os.path.abspath(request.folder_path)
    allowed_base = os.path.abspath(get_settings().allowed_base_path)

    if abs_path != allowed_base and not abs_path.startswith(allowed_base + os.sep):
        raise HTTPException(
            status_code=400,
            detail="Folder path is outside the allowed base directory",
        )

    # AC-1: validate existence and directory type
    if not os.path.isdir(abs_path):
        raise HTTPException(
            status_code=400,
            detail=f"Folder not found or not a directory: {request.folder_path}",
        )

    folder_name = os.path.basename(abs_path.rstrip(os.sep)) or abs_path

    # AC-1: reject duplicate active jobs (HTTP 409)
    with _jobs_lock:
        if folder_name in _active_jobs:
            raise HTTPException(
                status_code=409,
                detail=f"Ingestion already in progress for: {folder_name}",
            )
        job_id = str(uuid.uuid4())
        _active_jobs[folder_name] = job_id

    # Register folder in SQLite; ignore if already registered
    tracker = _get_tracker()
    try:
        tracker.register_folder(folder_name, abs_path)
    except FolderAlreadyRegisteredError:
        pass  # Re-triggering ingestion for an existing folder is valid

    # AC-2: dispatch background task (runs in a thread via anyio)
    background_tasks.add_task(_run_ingestion, abs_path, folder_name, job_id)

    return IngestJobResponse(job_id=job_id, folder=folder_name, status="started")


# ---------------------------------------------------------------------------
# GET /ingest/status — per-folder progress (AC-3, AC-4, AC-5)
# ---------------------------------------------------------------------------


@router.get("/status", response_model=list[FolderProgressResponse])
async def get_ingest_status() -> list[FolderProgressResponse]:
    """Return real-time per-folder ingestion progress (US_035 AC-3, AC-4, AC-5).

    Reads all registered folders from SQLite, aggregates per-file counts from
    ``ingestion_state``, and merges with the in-memory progress registry from
    ``parallel_ingestor`` (for live ETA data while a job is active).

    Returns an empty list when no folders have been registered (AC-5).
    Each item is validated by ``FolderProgressResponse`` before serialisation
    so that no unvalidated dicts reach the HTTP response (AC-4).
    """
    tracker = _get_tracker()
    folders = tracker.get_folders()

    result: list[FolderProgressResponse] = []
    for f in folders:
        folder_name: str = f["name"]
        raw_status: str = f["index_status"]

        summary = tracker.get_ingestion_summary(folder_name)
        files_done: int = summary["files_done"]
        files_total: int = summary["files_total"]
        error_count: int = summary["error_count"]
        errors: list[ErrorEntry] = [ErrorEntry(**e) for e in summary["errors"]]

        # Percentage: null when no files have been discovered yet
        percent: Optional[float] = (
            round(files_done / files_total * 100, 1) if files_total > 0 else None
        )

        # ETA: read from in-memory progress registry if job is active
        eta_seconds: Optional[int] = None
        with _jobs_lock:
            is_active = folder_name in _active_jobs
        if is_active:
            progress_snapshot = parallel_ingestor.get_folder_progress(folder_name)
            raw_eta = progress_snapshot.get("eta_seconds")
            eta_seconds = int(raw_eta) if raw_eta is not None else None

        # Map raw SQLite status to response Literal
        # "paused" is managed in-memory by the future PATCH endpoint (not US_035)
        status_map = {
            "pending": "pending",
            "indexing": "indexing",
            "indexed": "indexed",
            "error": "error",
        }
        status: str = status_map.get(raw_status, "pending")

        result.append(
            FolderProgressResponse(
                folder=folder_name,
                status=status,  # type: ignore[arg-type]
                percent=percent,
                files_done=files_done,
                files_total=files_total,
                eta_seconds=eta_seconds,
                error_count=error_count,
                errors=errors,
            )
        )

    return result

