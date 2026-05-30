"""
state_tracker.py — SQLite-backed ingestion state tracker and folder registry.

Maintains two tables in a local SQLite database (TR-009):

  ingestion_state   — per-file ingestion progress: status, hash, chunk counts,
                      and start/completion timestamps (DR-003).
  registered_folders — lifecycle record for each registered folder: path,
                       size, file count, and ingestion status (DR-004).

The module uses Python stdlib sqlite3 exclusively — no external dependencies.
WAL mode is enabled per connection to allow concurrent reads from multiple
ingestion worker threads without blocking the FastAPI event loop.

Design traceability:
  DR-003  ingestion_state table schema
  DR-004  registered_folders table schema
  TR-009  SQLite via Python stdlib sqlite3 for state tracking
  NFR-007 resume-safe processing via hash-based deduplication
"""

import logging
import os
import sqlite3
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

# Valid status values — enforced by the application layer to keep SQLite
# constraints lightweight (TEXT columns have no native enum constraint).
_FILE_STATUSES: frozenset[str] = frozenset({"pending", "in_progress", "done", "error"})
_FOLDER_STATUSES: frozenset[str] = frozenset({"pending", "indexing", "indexed", "error"})


class FolderAlreadyRegisteredError(ValueError):
    """Raised when a folder with the given name already exists in the registry.

    The ``registered_folders.name`` column is a PRIMARY KEY; attempting to
    insert a duplicate is rejected by SQLite.  Callers should surface this
    message to the user so they can rename or deregister the existing folder.
    """


def _compute_folder_stats(folder_path: str) -> tuple[int, int]:
    """Walk *folder_path* and return ``(total_size_bytes, file_count)``.

    Uses ``os.walk`` so symbolic links to directories are not followed by
    default, avoiding infinite loops on circular symlinks.  Unreadable files
    are silently skipped — their absence affects the count and size totals
    but does not abort folder registration.

    Args:
        folder_path: Absolute or relative path to the directory to measure.

    Returns:
        A ``(size_bytes, file_count)`` tuple.  Both values are ``0`` for an
        empty directory or when the path does not exist.
    """
    total_size = 0
    file_count = 0
    for dirpath, _dirs, files in os.walk(folder_path):
        for filename in files:
            try:
                total_size += os.path.getsize(os.path.join(dirpath, filename))
                file_count += 1
            except OSError:
                pass
    return total_size, file_count


def _utc_now() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat()


class StateTracker:
    """Manages ingestion state and the folder registry using SQLite.

    All public methods open a fresh connection, perform their operation inside
    a transaction (via the ``with conn:`` context manager), and close the
    connection.  This stateless design is safe for concurrent use from multiple
    threads — each thread gets its own connection.

    WAL mode (``PRAGMA journal_mode=WAL``) is set on every connection so
    readers never block writers and vice versa (NFR-007 concurrent safety).

    Example::

        tracker = StateTracker()                        # auto-creates DB + schema
        tracker.register_folder("Chest X-Rays", "/mnt/data/chest_xrays")
        tracker.upsert_file_state("Chest X-Rays", "/mnt/data/chest_xrays/img.dcm",
                                  file_hash="abc123", total_chunks=12)
        tracker.set_file_in_progress("Chest X-Rays", "/mnt/data/chest_xrays/img.dcm")
        # … ingestion …
        tracker.set_file_done("Chest X-Rays", "/mnt/data/chest_xrays/img.dcm",
                              chunks_done=12)
    """

    def __init__(self, db_path: Optional[str] = None) -> None:
        """Initialise the tracker and ensure the SQLite schema exists.

        The database file is created automatically if it does not exist —
        ``sqlite3.connect`` creates a new file at the given path.  Parent
        directories are also created if absent.

        Args:
            db_path: Absolute or relative path to the SQLite file.  If *None*,
                the value is read from ``Settings.sqlite_path`` at connect time
                (deferred import for test isolation).
        """
        self._db_path = db_path
        self.init_schema()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_db_path(self) -> str:
        """Resolve the SQLite file path, falling back to Settings if unset."""
        if self._db_path is not None:
            return self._db_path
        from config import get_settings  # noqa: PLC0415 — deferred to avoid circular import

        return get_settings().sqlite_path

    def _connect(self) -> sqlite3.Connection:
        """Open a new SQLite connection with WAL mode and Row factory.

        Creates parent directories if they do not exist so the first call on a
        fresh deployment does not fail with a ``FileNotFoundError``.

        Returns:
            An open ``sqlite3.Connection``.  The caller is responsible for
            closing it (always via ``try/finally``).

        Raises:
            sqlite3.DatabaseError: If the database file is corrupted.
            OSError: If the parent directory cannot be created.
        """
        path = self._get_db_path()
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)

        conn = sqlite3.connect(path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    # ------------------------------------------------------------------
    # Schema management
    # ------------------------------------------------------------------

    def init_schema(self) -> None:
        """Create both tables if they do not already exist (idempotent).

        Uses ``CREATE TABLE IF NOT EXISTS`` so repeated calls are safe.  A
        ``UNIQUE(folder_name, file_path)`` constraint on ``ingestion_state``
        enables the hash-aware upsert in :meth:`upsert_file_state`.

        Raises:
            sqlite3.DatabaseError: If the database is corrupted or inaccessible.
        """
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ingestion_state (
                        folder_name   TEXT NOT NULL,
                        file_path     TEXT NOT NULL,
                        file_hash     TEXT,
                        status        TEXT NOT NULL DEFAULT 'pending',
                        chunks_done   INT  NOT NULL DEFAULT 0,
                        total_chunks  INT  NOT NULL DEFAULT 0,
                        started_at    TEXT,
                        completed_at  TEXT,
                        error_message TEXT,
                        UNIQUE (folder_name, file_path)
                    );
                    """
                )
                # Idempotent migration: add error_message to pre-existing databases.
                try:
                    conn.execute(
                        "ALTER TABLE ingestion_state ADD COLUMN error_message TEXT;"
                    )
                except sqlite3.OperationalError:
                    pass  # column already exists
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS registered_folders (
                        name         TEXT PRIMARY KEY,
                        path         TEXT NOT NULL UNIQUE,
                        size_bytes   INT  NOT NULL DEFAULT 0,
                        file_count   INT  NOT NULL DEFAULT 0,
                        index_status TEXT NOT NULL DEFAULT 'pending',
                        created_at   TEXT NOT NULL
                    );
                    """
                )
            logger.info("SQLite schema ready at %r", self._get_db_path())
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Folder registry
    # ------------------------------------------------------------------

    def register_folder(self, name: str, path: str) -> None:
        """Register a new folder in the folder registry (AC-3).

        Computes ``size_bytes`` and ``file_count`` by walking *path*, then
        inserts a record with ``index_status='pending'`` and the current UTC
        timestamp.

        Args:
            name: Human-readable folder name.  Must be unique (PRIMARY KEY).
            path: Absolute filesystem path to the folder.

        Raises:
            FolderAlreadyRegisteredError: If a folder with *name* already
                exists in the registry.
            sqlite3.DatabaseError: On any other database error.
        """
        size_bytes, file_count = _compute_folder_stats(path)
        created_at = _utc_now()
        conn = self._connect()
        try:
            try:
                with conn:
                    conn.execute(
                        "INSERT INTO registered_folders "
                        "(name, path, size_bytes, file_count, index_status, created_at) "
                        "VALUES (?, ?, ?, ?, 'pending', ?);",
                        (name, path, size_bytes, file_count, created_at),
                    )
            except sqlite3.IntegrityError as exc:
                raise FolderAlreadyRegisteredError(
                    f"A folder with name {name!r} is already registered. "
                    "Deregister it first or choose a different name."
                ) from exc
        finally:
            conn.close()

    def update_folder_status(self, name: str, status: str) -> None:
        """Update the ``index_status`` for a registered folder.

        Args:
            name: Folder name as stored in the registry.
            status: New status.  Must be one of ``pending``, ``indexing``,
                ``indexed``, or ``error``.

        Raises:
            ValueError: If *status* is not a recognised folder status.
            sqlite3.DatabaseError: On any database error.
        """
        if status not in _FOLDER_STATUSES:
            raise ValueError(
                f"Invalid folder status {status!r}. "
                f"Must be one of {sorted(_FOLDER_STATUSES)}."
            )
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "UPDATE registered_folders SET index_status = ? WHERE name = ?;",
                    (status, name),
                )
        finally:
            conn.close()

    def get_folders(self) -> list[dict]:
        """Return all registered folders (AC-6).

        Returns:
            A list of dicts, one per row in ``registered_folders``, with keys:
            ``name``, ``path``, ``size_bytes``, ``file_count``,
            ``index_status``, ``created_at``.
        """
        conn = self._connect()
        try:
            cur = conn.execute(
                "SELECT name, path, size_bytes, file_count, index_status, created_at "
                "FROM registered_folders;"
            )
            return [dict(row) for row in cur.fetchall()]
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # File state management
    # ------------------------------------------------------------------

    def upsert_file_state(
        self,
        folder_name: str,
        file_path: str,
        file_hash: str,
        total_chunks: int = 0,
    ) -> None:
        """Insert or reset a file's ingestion state record.

        On first encounter, inserts with ``status='pending'``.
        On subsequent calls:
        - Same *file_hash*: the existing record is left untouched (preserves
          any in-progress or done state for resume safety, AC-5).
        - Different *file_hash*: the record is reset to ``status='pending'``
          with cleared timestamps and chunk counts (file changed → re-ingest).

        The ``ON CONFLICT … DO UPDATE SET … WHERE`` clause atomically handles
        both cases in a single statement without a separate SELECT.

        Args:
            folder_name: Name of the owning folder.
            file_path: Absolute path to the source file.
            file_hash: Current SHA-256 hex digest of the file.
            total_chunks: Expected number of text chunks (0 if unknown).

        Raises:
            sqlite3.DatabaseError: On any database error.
        """
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT INTO ingestion_state
                        (folder_name, file_path, file_hash, status, chunks_done, total_chunks)
                    VALUES (?, ?, ?, 'pending', 0, ?)
                    ON CONFLICT(folder_name, file_path) DO UPDATE SET
                        file_hash    = excluded.file_hash,
                        status       = 'pending',
                        chunks_done  = 0,
                        total_chunks = excluded.total_chunks,
                        started_at   = NULL,
                        completed_at = NULL
                    WHERE ingestion_state.file_hash != excluded.file_hash;
                    """,
                    (folder_name, file_path, file_hash, total_chunks),
                )
        finally:
            conn.close()

    def set_file_in_progress(self, folder_name: str, file_path: str) -> None:
        """Transition a file's status from ``pending`` to ``in_progress`` (AC-4).

        Sets ``started_at`` to the current UTC timestamp and persists
        immediately within the transaction.

        Args:
            folder_name: Name of the owning folder.
            file_path: Absolute path to the source file.

        Raises:
            sqlite3.DatabaseError: On any database error.
        """
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "UPDATE ingestion_state "
                    "SET status = 'in_progress', started_at = ? "
                    "WHERE folder_name = ? AND file_path = ?;",
                    (_utc_now(), folder_name, file_path),
                )
        finally:
            conn.close()

    def set_file_done(
        self, folder_name: str, file_path: str, chunks_done: int
    ) -> None:
        """Mark a file as successfully ingested.

        Sets ``status='done'``, updates ``chunks_done``, and records
        ``completed_at`` with the current UTC timestamp.

        Args:
            folder_name: Name of the owning folder.
            file_path: Absolute path to the source file.
            chunks_done: Total number of text chunks that were stored.

        Raises:
            sqlite3.DatabaseError: On any database error.
        """
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "UPDATE ingestion_state "
                    "SET status = 'done', chunks_done = ?, completed_at = ? "
                    "WHERE folder_name = ? AND file_path = ?;",
                    (chunks_done, _utc_now(), folder_name, file_path),
                )
        finally:
            conn.close()

    def set_file_error(
        self,
        folder_name: str,
        file_path: str,
        error_message: Optional[str] = None,
    ) -> None:
        """Mark a file as having encountered an ingestion error (AC-5, US_016).

        The ``file_hash``, ``started_at``, and ``chunks_done`` fields are
        preserved so diagnostics can identify what was attempted before failure.
        The optional *error_message* is stored in the ``error_message`` column
        so operators can diagnose failures without inspecting logs.

        Args:
            folder_name: Name of the owning folder.
            file_path: Absolute path to the source file.
            error_message: Human-readable description of the exception that
                caused the failure, or *None* if unavailable.

        Raises:
            sqlite3.DatabaseError: On any database error.
        """
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "UPDATE ingestion_state "
                    "SET status = 'error', error_message = ? "
                    "WHERE folder_name = ? AND file_path = ?;",
                    (error_message, folder_name, file_path),
                )
        finally:
            conn.close()

    def reset_in_progress_to_pending(self, folder_name: str) -> int:
        """Reset all ``in_progress`` files for *folder_name* to ``pending`` (AC-4, US_016).

        Called once per folder at the start of each ingestion run so that
        partial work from a previously interrupted session is re-processed
        cleanly rather than remaining stuck in ``in_progress``.

        Args:
            folder_name: Name of the folder whose stale rows should be reset.

        Returns:
            Number of rows that were reset.

        Raises:
            sqlite3.DatabaseError: On any database error.
        """
        conn = self._connect()
        try:
            with conn:
                cur = conn.execute(
                    "UPDATE ingestion_state "
                    "SET status = 'pending', started_at = NULL "
                    "WHERE folder_name = ? AND status = 'in_progress';",
                    (folder_name,),
                )
                return cur.rowcount
        finally:
            conn.close()

    def update_total_chunks(self, folder_name: str, file_path: str, total_chunks: int) -> None:
        """Set the expected chunk count once parsing is complete (AC-6, US_016).

        Called after the parse step so that the progress snapshot reflects the
        real expected total before embedding begins.

        Args:
            folder_name: Name of the owning folder.
            file_path: Absolute path to the source file.
            total_chunks: Number of text chunks produced by the parser.

        Raises:
            sqlite3.DatabaseError: On any database error.
        """
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "UPDATE ingestion_state SET total_chunks = ? "
                    "WHERE folder_name = ? AND file_path = ?;",
                    (total_chunks, folder_name, file_path),
                )
        finally:
            conn.close()

    def update_chunks_done(self, folder_name: str, file_path: str, chunks_done: int) -> None:
        """Update the completed-chunk counter mid-ingestion (AC-6, US_016).

        Called after each individual chunk is successfully stored so that the
        progress snapshot always reflects the latest count.

        Args:
            folder_name: Name of the owning folder.
            file_path: Absolute path to the source file.
            chunks_done: Running count of successfully stored chunks so far.

        Raises:
            sqlite3.DatabaseError: On any database error.
        """
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "UPDATE ingestion_state SET chunks_done = ? "
                    "WHERE folder_name = ? AND file_path = ?;",
                    (chunks_done, folder_name, file_path),
                )
        finally:
            conn.close()

    def get_done_files(self, folder_name: str) -> list[dict]:
        """Return all files with ``status='done'`` for *folder_name* (AC-5).

        Callers compare each record's ``file_hash`` against the current file
        hash to determine whether the file needs re-ingestion (hash changed)
        or can be skipped (hash matches, DR-005 resume logic).

        Args:
            folder_name: Name of the folder to query.

        Returns:
            A list of dicts with keys: ``folder_name``, ``file_path``,
            ``file_hash``, ``status``, ``chunks_done``, ``total_chunks``,
            ``started_at``, ``completed_at``.
            Returns an empty list if no done files exist for the folder.

        Raises:
            sqlite3.DatabaseError: On any database error.
        """
        conn = self._connect()
        try:
            cur = conn.execute(
                "SELECT folder_name, file_path, file_hash, status, "
                "chunks_done, total_chunks, started_at, completed_at "
                "FROM ingestion_state "
                "WHERE folder_name = ? AND status = 'done';",
                (folder_name,),
            )
            return [dict(row) for row in cur.fetchall()]
        finally:
            conn.close()

    def get_ingestion_summary(self, folder_name: str) -> dict:
        """Return per-folder file counts and recent errors from ingestion_state (US_035 AC-3).

        Aggregates ``ingestion_state`` rows for *folder_name* to produce the
        counters and error list consumed by ``GET /ingest/status``.  The query
        uses a single GROUP BY pass for counts and a separate LIMIT 10 query
        for error details, keeping both queries lightweight.

        Args:
            folder_name: Name of the folder to summarise.

        Returns:
            Dict with keys:
                ``files_done``   — count of rows with ``status='done'``.
                ``files_total``  — total rows for the folder.
                ``error_count``  — count of rows with ``status='error'``.
                ``errors``       — list of up to 10 ``{file, message}`` dicts,
                                   most recent first.
        """
        conn = self._connect()
        try:
            cur = conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM ingestion_state "
                "WHERE folder_name = ? GROUP BY status;",
                (folder_name,),
            )
            counts: dict[str, int] = {row["status"]: row["cnt"] for row in cur.fetchall()}
            files_done = counts.get("done", 0)
            files_total = sum(counts.values())
            error_count = counts.get("error", 0)

            cur2 = conn.execute(
                "SELECT file_path, error_message FROM ingestion_state "
                "WHERE folder_name = ? AND status = 'error' "
                "ORDER BY ROWID DESC LIMIT 10;",
                (folder_name,),
            )
            errors = [
                {"file": row["file_path"], "message": row["error_message"] or ""}
                for row in cur2.fetchall()
            ]
            return {
                "files_done": files_done,
                "files_total": files_total,
                "error_count": error_count,
                "errors": errors,
            }
        finally:
            conn.close()
