"""
routers/folders.py — Folders API (US_036).

Implements two endpoints:

  GET /folders
      Returns all registered folders as a list of ``FolderMetadata`` objects
      sourced from the SQLite ``registered_folders`` table (AC-1, AC-2).
      ``indexed_file_count`` is derived from ``ingestion_state`` done-rows.

  POST /folders/register
      Validates the submitted path (AC-3, AC-4), registers the folder in
      SQLite, and returns HTTP 201 with the new ``FolderMetadata``.
      HTTP 409 is returned if the folder is already registered.

OWASP AC-4 / A01: path traversal prevention via ``os.path.abspath()`` and
``ALLOWED_BASE_PATH`` boundary check (identical pattern to US_035).
"""

import logging
import os

from fastapi import APIRouter, HTTPException

from config import get_settings
from schemas import FolderMetadata, IngestRequest
from state_tracker import FolderAlreadyRegisteredError, StateTracker

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/folders", tags=["folders"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_tracker() -> StateTracker:
    """Return a fresh StateTracker using the configured SQLite path."""
    return StateTracker(db_path=get_settings().sqlite_path)


def _row_to_metadata(tracker: StateTracker, row: dict) -> FolderMetadata:
    """Convert a ``registered_folders`` row dict to a ``FolderMetadata`` object.

    ``size_mb`` is derived from the stored ``size_bytes`` value.
    ``indexed_file_count`` is fetched from ``ingestion_state`` done-rows.
    ``registered_at`` maps from the stored ``created_at`` column.

    Args:
        tracker: StateTracker instance (reused to avoid extra connections).
        row:     Dict from ``StateTracker.get_folders()`` for a single folder.

    Returns:
        Validated ``FolderMetadata`` instance.
    """
    size_bytes: int = row.get("size_bytes", 0)
    size_mb = round(size_bytes / (1024 * 1024), 2)

    summary = tracker.get_ingestion_summary(row["name"])
    indexed_file_count = summary["files_done"]

    return FolderMetadata(
        name=row["name"],
        path=row["path"],
        size_mb=size_mb,
        file_count=row.get("file_count", 0),
        index_status=row["index_status"],
        indexed_file_count=indexed_file_count,
        registered_at=row.get("created_at", ""),
    )


# ---------------------------------------------------------------------------
# GET /folders — list all registered folders (AC-1, AC-2)
# ---------------------------------------------------------------------------


@router.get("", response_model=list[FolderMetadata])
async def get_folders() -> list[FolderMetadata]:
    """Return all registered folders with metadata (US_036 AC-1, AC-2).

    Reads ``registered_folders`` from SQLite and augments each row with
    ``indexed_file_count`` from ``ingestion_state``.  File counts and sizes
    are read from pre-computed SQLite columns — no filesystem walk is
    performed on this hot path (edge case: sub-100ms even for large folders).

    Returns an empty list when no folders are registered (AC-2).
    """
    tracker = _get_tracker()
    rows = tracker.get_folders()
    return [_row_to_metadata(tracker, row) for row in rows]


# ---------------------------------------------------------------------------
# POST /folders/register — register a new folder (AC-3, AC-4)
# ---------------------------------------------------------------------------


@router.post("/register", status_code=201, response_model=FolderMetadata)
async def register_folder(request: IngestRequest) -> FolderMetadata:
    """Register a new folder and return its metadata (US_036 AC-3, AC-4).

    Validates the path, checks it falls within ``ALLOWED_BASE_PATH``, inserts
    it into SQLite, and returns HTTP 201 with the new ``FolderMetadata``.

    HTTP 400: path does not exist, is not a directory, or is outside
              ``ALLOWED_BASE_PATH`` (OWASP A01 path traversal guard).
    HTTP 409: folder already registered (duplicate ``path`` or ``name``).
    """
    # AC-4: resolve canonical path to neutralise ../  sequences
    abs_path = os.path.abspath(request.folder_path)
    allowed_base = os.path.abspath(get_settings().allowed_base_path)

    if abs_path != allowed_base and not abs_path.startswith(allowed_base + os.sep):
        raise HTTPException(
            status_code=400,
            detail="Folder path is outside the allowed base directory",
        )

    # AC-3: validate existence and directory type
    if not os.path.isdir(abs_path):
        raise HTTPException(
            status_code=400,
            detail=f"Folder not found or not a directory: {request.folder_path}",
        )

    folder_name = os.path.basename(abs_path.rstrip(os.sep)) or abs_path

    tracker = _get_tracker()
    try:
        tracker.register_folder(folder_name, abs_path)
    except FolderAlreadyRegisteredError:
        raise HTTPException(
            status_code=409,
            detail=f"Folder already registered: {folder_name}",
        )

    # Fetch the newly inserted row to get pre-computed size/count values
    rows = tracker.get_folders()
    row = next((r for r in rows if r["name"] == folder_name), None)
    if row is None:
        # Should never happen immediately after insert; guard for safety
        raise HTTPException(status_code=500, detail="Folder registration failed.")

    return _row_to_metadata(tracker, row)

