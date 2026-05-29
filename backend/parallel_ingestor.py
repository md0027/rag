"""
parallel_ingestor.py — Parallel folder ingestion with live progress reporting.

Submits up to four registered folder ingestion jobs concurrently using
``ThreadPoolExecutor(max_workers=4)``, tracks per-folder progress in a
thread-safe registry, and enforces a 15.5 GB RSS hard limit with an
early-warning at 12 GB.

Design traceability:
  FR-010  Parallel folder ingestion (up to 4 concurrent threads)
  FR-013  Live per-folder progress reporting (percentage, ETA, error count)
  TR-014  ThreadPoolExecutor-based parallel processing
  NFR-002 Peak memory < 16 GB; WARNING at 12 GB; MemoryError at 15.5 GB
  NFR-006 Error isolation at folder and file levels

Dependencies (upstream stories):
  US_007  SQLite state tracker (invoked inside file_ingestor callable)
  US_014  Embedder module (invoked inside file_ingestor callable)
  The ``file_ingestor`` callable is injectable so this module does not hard-
  depend on US_016 (per-file pipeline) at this story boundary.
"""

import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, Dict, List, Optional

import psutil

from folder_scanner import scan_folder

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Maximum number of concurrent folder-ingestion threads (AC-1, TR-014).
_MAX_WORKERS: int = 4

#: RSS soft limit in bytes — logs a WARNING when crossed (AC-5).
_MEMORY_SOFT_LIMIT_BYTES: int = int(12 * 1024 ** 3)

#: RSS hard limit in bytes — raises ``MemoryError`` when crossed (AC-5).
_MEMORY_HARD_LIMIT_BYTES: int = int(15.5 * 1024 ** 3)

# ---------------------------------------------------------------------------
# Per-folder progress state
# ---------------------------------------------------------------------------


class _FolderProgress:
    """Thread-safe progress accumulator for a single folder.

    ``files_done`` counts all attempted files (successful **and** failed) so
    that ``percentage`` reaches 100 % even when errors occur (AC-2).
    ``_file_durations`` records only successful file durations to avoid
    inflating the ETA estimate with the typically-short failed-file paths.
    """

    __slots__ = (
        "folder_name",
        "files_total",
        "files_done",
        "error_count",
        "_file_durations",
        "_lock",
    )

    def __init__(self, folder_name: str, files_total: int) -> None:
        self.folder_name = folder_name
        self.files_total = files_total
        self.files_done: int = 0
        self.error_count: int = 0
        self._file_durations: List[float] = []
        self._lock = threading.Lock()

    def record_file_done(self, duration: float) -> None:
        """Record a successfully processed file and its wall-clock duration."""
        with self._lock:
            self.files_done += 1
            self._file_durations.append(duration)

    def record_error(self) -> None:
        """Record a failed file (increments both files_done and error_count)."""
        with self._lock:
            self.files_done += 1
            self.error_count += 1

    def snapshot(self) -> dict:
        """Return an immutable progress snapshot (thread-safe).

        Returns:
            Dict with keys ``percentage``, ``files_done``, ``files_total``,
            ``eta_seconds`` (or ``None``), and ``error_count`` (AC-2, AC-3).
        """
        with self._lock:
            done = self.files_done
            total = self.files_total
            errors = self.error_count
            durations = list(self._file_durations)

        if total == 0:
            percentage = 100.0
        else:
            percentage = done / total * 100.0

        eta_seconds: Optional[float] = None
        if durations:
            avg = sum(durations) / len(durations)
            remaining = max(0, total - done)
            eta_seconds = float(remaining * avg)

        return {
            "percentage": percentage,
            "files_done": done,
            "files_total": total,
            "eta_seconds": eta_seconds,
            "error_count": errors,
        }


# ---------------------------------------------------------------------------
# Thread-safe progress registry
# ---------------------------------------------------------------------------

#: Module-level registry mapping folder_name → _FolderProgress.
_progress_registry: Dict[str, _FolderProgress] = {}
_registry_lock = threading.Lock()


def _folder_name_from_path(folder_path: str) -> str:
    """Extract the leaf folder name from a path, handling trailing separators."""
    stripped = folder_path.rstrip("/\\")
    name = os.path.basename(stripped)
    return name if name else folder_path


def _get_or_create_progress(folder_name: str, files_total: int) -> _FolderProgress:
    """Return the existing progress entry or create a new one (thread-safe)."""
    with _registry_lock:
        if folder_name not in _progress_registry:
            _progress_registry[folder_name] = _FolderProgress(folder_name, files_total)
        return _progress_registry[folder_name]


# ---------------------------------------------------------------------------
# Memory guard
# ---------------------------------------------------------------------------


def _check_memory() -> None:
    """Inspect current-process RSS and enforce memory limits (AC-5, NFR-002).

    Logs a WARNING when RSS exceeds ``_MEMORY_SOFT_LIMIT_BYTES`` (12 GB) and
    raises ``MemoryError`` when it exceeds ``_MEMORY_HARD_LIMIT_BYTES`` (15.5 GB).
    Called once per file inside the ingestion loop so that the check is
    proportional to workload without being a bottleneck.
    """
    rss = psutil.Process().memory_info().rss
    if rss >= _MEMORY_HARD_LIMIT_BYTES:
        raise MemoryError(
            f"Process RSS {rss / (1024 ** 3):.1f} GB exceeds hard limit "
            f"{_MEMORY_HARD_LIMIT_BYTES / (1024 ** 3):.1f} GB; "
            "aborting folder ingestion to protect system stability."
        )
    if rss >= _MEMORY_SOFT_LIMIT_BYTES:
        logger.warning(
            "Process RSS %.1f GB is approaching the hard memory limit "
            "(%.1f GB). Consider reducing parallel workers.",
            rss / (1024 ** 3),
            _MEMORY_HARD_LIMIT_BYTES / (1024 ** 3),
        )


# ---------------------------------------------------------------------------
# Default (stub) file ingestor
# ---------------------------------------------------------------------------


def _noop_file_ingestor(file_path: str, folder_name: str) -> None:
    """No-op placeholder for per-file processing.

    Replaced by the full parse → chunk → embed → store pipeline delivered in
    US_016.  Present here so that ``run_parallel_ingestion`` is independently
    testable at this story boundary without a hard US_016 dependency.
    """


# ---------------------------------------------------------------------------
# Per-folder worker (runs inside ThreadPoolExecutor)
# ---------------------------------------------------------------------------


def _ingest_folder(
    folder_path: str,
    file_ingestor: Callable[[str, str], None],
) -> dict:
    """Scan and ingest all files in *folder_path* (executes in a worker thread).

    Scans for supported files via :func:`folder_scanner.scan_folder`, creates
    a :class:`_FolderProgress` entry, then processes each file inside a
    try/except block.  Per-file failures increment the error counter and do
    not abort the folder (AC-6).  A memory check precedes each file (AC-5).

    Args:
        folder_path: Absolute or relative path to the folder to ingest.
        file_ingestor: Callable ``(file_path, folder_name) -> None`` that
            performs the full per-file pipeline.

    Returns:
        Final :meth:`_FolderProgress.snapshot` dict for the folder.

    Raises:
        FileNotFoundError: When *folder_path* does not exist.
        ValueError: When *folder_path* is not a directory.
        MemoryError: When process RSS exceeds the hard memory limit (AC-5).
    """
    folder_name = _folder_name_from_path(folder_path)

    # Scan raises FileNotFoundError / ValueError if folder is invalid;
    # allow those to propagate to the executor future (AC-4 isolation).
    file_paths = scan_folder(folder_path)

    progress = _get_or_create_progress(folder_name, len(file_paths))

    for file_path in file_paths:
        _check_memory()  # may raise MemoryError — propagates to future (AC-5)
        t_start = time.monotonic()
        try:
            file_ingestor(file_path, folder_name)
            duration = time.monotonic() - t_start
            progress.record_file_done(duration)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "File ingestion failed [folder=%s, file=%s]: %s",
                folder_name,
                file_path,
                exc,
            )
            progress.record_error()

    return progress.snapshot()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def run_parallel_ingestion(
    folder_paths: List[str],
    file_ingestor: Callable[[str, str], None] = _noop_file_ingestor,
) -> Dict[str, dict]:
    """Ingest folders concurrently using ``ThreadPoolExecutor`` (FR-010, TR-014).

    Submits each unique folder path to a pool of up to four worker threads.
    Waits for all futures to resolve before returning.  Individual folder
    failures are caught and logged; they do not prevent sibling folders from
    completing (AC-4).

    Args:
        folder_paths: List of folder paths to ingest.  Duplicates are silently
            de-duplicated before submission (edge case).
        file_ingestor: Per-file callable ``(file_path, folder_name) -> None``.
            Defaults to a no-op stub; inject the full pipeline from US_016 for
            production use.

    Returns:
        Dict mapping ``folder_name → final progress snapshot`` for every
        submitted folder.  Returns ``{}`` when *folder_paths* is empty (edge).
    """
    if not folder_paths:
        logger.info(
            "run_parallel_ingestion called with an empty folder list; "
            "no executor will be created."
        )
        return {}

    # De-duplicate while preserving insertion order (edge case).
    seen: set = set()
    unique_paths: List[str] = []
    for path in folder_paths:
        if path not in seen:
            seen.add(path)
            unique_paths.append(path)

    results: Dict[str, dict] = {}

    # Build (future, folder_name) pairs before the executor context exits so
    # that we can collect results after all futures are guaranteed complete.
    submissions: List[tuple] = []

    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as executor:
        for folder_path in unique_paths:
            folder_name = _folder_name_from_path(folder_path)
            future = executor.submit(_ingest_folder, folder_path, file_ingestor)
            submissions.append((future, folder_name))

        # The executor __exit__ waits for all futures; results are ready here.
        for future, folder_name in submissions:
            try:
                snapshot = future.result()
            except Exception as exc:  # noqa: BLE001 — per-folder isolation (AC-4)
                logger.error(
                    "Folder ingestion terminated with error [folder=%s]: %s",
                    folder_name,
                    exc,
                )
                snapshot = get_folder_progress(folder_name)
            results[folder_name] = snapshot

    return results


def get_folder_progress(folder_name: str) -> dict:
    """Return the latest progress snapshot for *folder_name* (FR-013).

    Thread-safe; may be called from any thread while ingestion is running.

    Args:
        folder_name: Leaf name of the folder (not the full path).

    Returns:
        Progress dict with keys ``percentage``, ``files_done``, ``files_total``,
        ``eta_seconds``, and ``error_count``.  Returns a zero-state default
        when the folder has not yet been registered (edge case — query before
        ingestion starts).
    """
    with _registry_lock:
        progress = _progress_registry.get(folder_name)

    if progress is None:
        return {
            "percentage": 0.0,
            "files_done": 0,
            "files_total": 0,
            "eta_seconds": None,
            "error_count": 0,
        }

    return progress.snapshot()
