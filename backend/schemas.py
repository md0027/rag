"""
schemas.py — Pydantic v2 API schemas for the Radiology RAG backend (US_026).

All models use ``ConfigDict(frozen=True, extra="forbid")`` so that:
- Validated request objects are immutable downstream (AC-6)
- Unexpected fields in request bodies return HTTP 422 automatically rather
  than being silently ignored (edge case: extra fields in request body)

Request schemas (AC-1):
    ChatRequest            POST /chat
    IngestRequest          POST /ingest/folder
    FolderRegisterRequest  POST /folders

Response schemas (AC-2):
    IngestStatusResponse   GET  /ingest/{folder_name}/status  (legacy)
    IngestJobResponse      POST /ingest/folder  (US_035)
    ErrorEntry             nested in FolderProgressResponse
    FolderProgressResponse GET  /ingest/status  (US_035)
    FolderMeta             (nested inside FolderListResponse)
    FolderListResponse     GET  /folders
"""

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Shared config — applied to every model in this module (AC-6)
# ---------------------------------------------------------------------------

_FROZEN_FORBID = ConfigDict(frozen=True, extra="forbid")


# ---------------------------------------------------------------------------
# Request schemas (AC-1)
# ---------------------------------------------------------------------------


class ChatRequest(BaseModel):
    """Request body for ``POST /chat``.

    Fields:
        message:    The user's natural-language query (max 4096 chars; AC-6).
        folders:    List of registered folder names to restrict retrieval to.
                    An empty list means "search all registered folders".
        modality:   Retrieval modality: "text", "images", or "both" (default).
        provider:   Provider name to resolve via ``ProviderRegistry``
                    (default: "claude"). Unknown names return HTTP 400.
        session_id: Optional session identifier for conversation memory lookup
                    (AC-1, US_020).
    """

    model_config = _FROZEN_FORBID

    message: Annotated[str, Field(min_length=1, max_length=4096)]
    folders: list[str] = []
    modality: Literal["text", "images", "both"] = "both"
    provider: Literal["claude", "ollama", "gemini"] = "claude"
    session_id: Optional[str] = None


class IngestRequest(BaseModel):
    """Request body for ``POST /ingest``.

    Fields:
        folder_path: Absolute or relative path to the folder to ingest.
    """

    model_config = _FROZEN_FORBID

    folder_path: str


class FolderRegisterRequest(BaseModel):
    """Request body for ``POST /folders`` (folder registration).

    Fields:
        path: Filesystem path of the folder to register.
    """

    model_config = _FROZEN_FORBID

    path: str


# ---------------------------------------------------------------------------
# Response schemas (AC-2)
# ---------------------------------------------------------------------------


class IngestStatusResponse(BaseModel):
    """Response body for ``GET /ingest/{folder_name}/status``.

    Fields:
        folder_name:   Name of the folder being ingested.
        percentage:    Completion percentage in [0.0, 100.0].
        files_done:    Number of files fully ingested.
        files_total:   Total number of files in the ingestion job.
        eta_seconds:   Estimated seconds to completion, or ``null`` when unknown.
                       The React frontend must handle ``null`` without crashing.
        error_count:   Number of files that failed ingestion.
    """

    model_config = _FROZEN_FORBID

    folder_name: str
    percentage: float
    files_done: int
    files_total: int
    eta_seconds: float | None
    error_count: int


class FolderMeta(BaseModel):
    """Metadata for a single registered folder (nested in FolderListResponse).

    Fields:
        name:       Display name of the folder.
        path:       Filesystem path.
        file_count: Number of files in the folder.
        size_bytes: Total size of all files in bytes.
        status:     Ingestion status string (e.g., "ready", "ingesting", "error").
    """

    model_config = _FROZEN_FORBID

    name: str
    path: str
    file_count: int
    size_bytes: int
    status: str


class FolderListResponse(BaseModel):
    """Response body for ``GET /folders``.

    Fields:
        folders: List of registered folder metadata objects.
    """

    model_config = _FROZEN_FORBID

    folders: list[FolderMeta]


# ---------------------------------------------------------------------------
# US_035 schemas
# ---------------------------------------------------------------------------


class IngestJobResponse(BaseModel):
    """Response body for ``POST /ingest/folder`` (US_035 AC-2).

    Fields:
        job_id: UUID4 identifier for the background ingestion job.
        folder: Leaf folder name derived from the submitted path.
        status: Always ``"started"`` on a successful 202 response.
    """

    model_config = _FROZEN_FORBID

    job_id: str
    folder: str
    status: Literal["started"]


class ErrorEntry(BaseModel):
    """A single per-file ingestion error (nested in FolderProgressResponse).

    Fields:
        file:    Absolute path of the file that failed.
        message: Human-readable error description from the exception.
    """

    model_config = _FROZEN_FORBID

    file: str
    message: str


class FolderProgressResponse(BaseModel):
    """Per-folder ingestion progress item for ``GET /ingest/status`` (US_035 AC-3, AC-4).

    Fields:
        folder:      Leaf folder name.
        status:      One of ``pending``, ``indexing``, ``paused``, ``indexed``, ``error``.
        percent:     Completion percentage 0–100, or ``null`` when ``files_total`` is zero.
        files_done:  Number of files fully ingested.
        files_total: Total files discovered in the folder.
        eta_seconds: Estimated seconds to completion, or ``null`` when unknown.
        error_count: Number of files that failed ingestion.
        errors:      Up to 10 most recent per-file error records.
    """

    model_config = _FROZEN_FORBID

    folder: str
    status: Literal["pending", "indexing", "paused", "indexed", "error"]
    percent: float | None
    files_done: int
    files_total: int
    eta_seconds: int | None
    error_count: int
    errors: list[ErrorEntry]


# ---------------------------------------------------------------------------
# US_036 schemas
# ---------------------------------------------------------------------------


class FolderMetadata(BaseModel):
    """Metadata for a single registered folder (US_036 AC-1, AC-3).

    Returned by ``GET /folders`` and ``POST /folders/register``.

    Fields:
        name:               Leaf folder name (final path component).
        path:               Absolute filesystem path.
        size_mb:            Total disk size of all files in megabytes.
        file_count:         Total number of files discovered at registration time.
        index_status:       One of ``pending``, ``indexing``, ``indexed``, ``error``.
        indexed_file_count: Number of files fully ingested (``status='done'`` rows).
        registered_at:      ISO 8601 UTC timestamp of folder registration.
    """

    model_config = _FROZEN_FORBID

    name: str
    path: str
    size_mb: float
    file_count: int
    index_status: Literal["pending", "indexing", "indexed", "error"]
    indexed_file_count: int
    registered_at: str
