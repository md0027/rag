"""
file_ingestor.py — Resume-safe per-file ingestion state machine with error isolation.

Implements the per-file pipeline:

  1. Compute SHA-256 hash of the file on disk.
  2. Skip files already marked ``done`` whose hash is unchanged (AC-3).
  3. Upsert the ``ingestion_state`` row to ``pending`` (insert if new; reset if hash changed).
  4. Transition to ``in_progress`` (AC-2).
  5. Execute the injectable pipeline: parse → chunk → embed → store.
  6. Increment ``chunks_done`` in state after each successful store (AC-6).
  7. Transition to ``done`` on success (AC-2).
  8. On any exception: persist the error message, transition to ``error``, re-raise
     so that ``parallel_ingestor`` can increment its ``error_count`` (AC-5, US_015 AC-6).

AC-4 startup recovery is handled inside the closure returned by ``make_file_ingestor``:
the first call for each folder within a single ingestion run resets any ``in_progress``
rows left over from a previous interrupted session.

Design traceability:
  FR-011  Resume-safe file ingestion with hash-based skip
  FR-012  Per-file error isolation with state machine
  NFR-007 Checkpoint-based resume safety
  NFR-008 File-level error isolation
"""

import hashlib
import logging
import os
import threading
from typing import Any, Callable, List, Optional

from state_tracker import StateTracker

logger = logging.getLogger(__name__)

# Block size for SHA-256 streaming reads (64 KB keeps memory usage flat for large PDFs).
_HASH_BLOCK_SIZE: int = 65_536


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------


def compute_file_hash(file_path: str) -> str:
    """Return the SHA-256 hex digest of the file at *file_path* (AC-1, AC-3).

    Reads the file in :data:`_HASH_BLOCK_SIZE` chunks so large PDF / DICOM
    files are processed without loading the entire content into memory.

    Args:
        file_path: Absolute or relative path to the file to hash.

    Returns:
        64-character lowercase hex string, e.g.
        ``'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'``.

    Raises:
        OSError: If the file cannot be opened or read.
    """
    sha = hashlib.sha256()
    with open(file_path, "rb") as fh:
        while block := fh.read(_HASH_BLOCK_SIZE):
            sha.update(block)
    return sha.hexdigest()


def should_skip_file(
    file_path: str,
    folder_name: str,
    current_hash: str,
    tracker: StateTracker,
) -> bool:
    """Return ``True`` if the file is already done with the same hash (AC-3).

    Queries the ``done`` rows for *folder_name* and compares their stored
    ``file_hash`` against *current_hash*.  A match means the file was fully
    ingested in a previous run and has not changed on disk — it can be skipped.

    Args:
        file_path: Absolute path to the source file.
        folder_name: Name of the owning folder.
        current_hash: SHA-256 hex digest of the file as it exists right now.
        tracker: StateTracker instance for querying ingestion state.

    Returns:
        ``True`` if the file should be skipped; ``False`` if it needs processing.
    """
    for row in tracker.get_done_files(folder_name):
        if row["file_path"] == file_path and row["file_hash"] == current_hash:
            return True
    return False


# ---------------------------------------------------------------------------
# Default no-op pipeline stubs (replaced in production by real callables)
# ---------------------------------------------------------------------------


def _noop_parse_and_chunk(file_path: str) -> List[str]:
    """No-op stub: returns an empty chunk list.  Replaced in production."""
    return []


def _noop_embed(chunks: List[str]) -> List[Any]:
    """No-op stub: returns an empty list.  Replaced in production."""
    return []


def _noop_store(
    file_path: str,
    folder_name: str,
    chunk_text: str,
    embedding: Any,
    chunk_index: int,
) -> None:
    """No-op stub: does nothing.  Replaced in production."""


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def make_file_ingestor(
    tracker: StateTracker,
    parse_and_chunk_fn: Callable[[str], List[str]] = _noop_parse_and_chunk,
    embed_fn: Callable[[List[str]], Any] = _noop_embed,
    store_fn: Callable[[str, str, str, Any, int], None] = _noop_store,
) -> Callable[[str, str], None]:
    """Return a thread-safe per-file ingestor callable for use with ``parallel_ingestor``.

    The returned ``ingest_file(file_path, folder_name)`` function:

    * Satisfies the ``file_ingestor`` signature expected by
      ``parallel_ingestor.run_parallel_ingestion``.
    * Is safe to call from multiple threads concurrently — the per-folder
      initialisation guard uses a ``threading.Lock``.
    * Injects pipeline behaviour via *parse_and_chunk_fn*, *embed_fn*, and
      *store_fn* so each step can be replaced for testing or future extension.

    Args:
        tracker: ``StateTracker`` instance for SQLite state persistence.
        parse_and_chunk_fn: ``(file_path) -> List[str]`` — parse a file and
            return its text chunks as plain strings.
        embed_fn: ``(chunks) -> embeddings`` — embed a list of text chunks;
            the returned value must support integer indexing (e.g. a list or
            numpy array).
        store_fn: ``(file_path, folder_name, chunk_text, embedding, chunk_index)``
            — persist a single chunk+embedding pair; called once per chunk.

    Returns:
        A callable ``(file_path: str, folder_name: str) -> None``.
    """
    initialized_folders: set = set()
    init_lock = threading.Lock()

    def ingest_file(file_path: str, folder_name: str) -> None:
        """Process one file through the full state-machine pipeline (US_016).

        State transitions (AC-2):
            pending → in_progress → done
                                  ↘ error

        On exception, the state row is updated to ``error`` with the exception
        message, then the exception is **re-raised** so that
        ``parallel_ingestor._ingest_folder``'s ``except`` block can increment
        ``error_count`` (US_015 AC-6).  The exception never propagates beyond
        ``parallel_ingestor``'s per-file try/except, so other files continue
        processing (AC-5).

        Args:
            file_path: Absolute path to the file to ingest.
            folder_name: Name of the folder that owns this file.

        Raises:
            FileNotFoundError: If the file does not exist on disk.
            Exception: Any exception raised by the pipeline steps, after the
                state row has been updated to ``error``.
        """
        # AC-4: Reset stale in_progress rows exactly once per folder per run.
        with init_lock:
            if folder_name not in initialized_folders:
                reset_count = tracker.reset_in_progress_to_pending(folder_name)
                if reset_count:
                    logger.info(
                        "Reset %d in_progress file(s) to pending for folder %r (AC-4).",
                        reset_count,
                        folder_name,
                    )
                initialized_folders.add(folder_name)

        # Edge case: file deleted between runs.
        if not os.path.exists(file_path):
            logger.warning(
                "File not found at resume time; marking as error. path=%r", file_path
            )
            try:
                tracker.upsert_file_state(folder_name, file_path, "", total_chunks=0)
                tracker.set_file_in_progress(folder_name, file_path)
                tracker.set_file_error(
                    folder_name, file_path, error_message="file_not_found"
                )
            except Exception as db_exc:
                logger.warning(
                    "State write failed for missing file %r: %s", file_path, db_exc
                )
            raise FileNotFoundError(f"File not found: {file_path}")

        # Compute SHA-256 hash (AC-1, AC-3).
        file_hash = compute_file_hash(file_path)

        # AC-3: Skip files already done with the same hash.
        if should_skip_file(file_path, folder_name, file_hash, tracker):
            logger.debug(
                "Skipping already-ingested file (hash unchanged). path=%r", file_path
            )
            return

        # Upsert state row — inserts on first encounter; resets to pending if hash changed;
        # leaves existing row untouched if hash is unchanged but status is pending/error.
        tracker.upsert_file_state(folder_name, file_path, file_hash, total_chunks=0)

        # Transition to in_progress (AC-2).
        tracker.set_file_in_progress(folder_name, file_path)

        try:
            # ---- Parse and chunk ------------------------------------------------
            chunks = parse_and_chunk_fn(file_path)
            total_chunks = len(chunks)

            # Update total_chunks now that parsing is complete (AC-6).
            tracker.update_total_chunks(folder_name, file_path, total_chunks)

            # Zero-chunk file: immediately done, no embedding required (edge case).
            if total_chunks == 0:
                logger.debug(
                    "Zero-chunk file; marking done immediately. path=%r", file_path
                )
                tracker.set_file_done(folder_name, file_path, chunks_done=0)
                return

            # ---- Embed ----------------------------------------------------------
            embeddings = embed_fn(chunks)

            # ---- Store chunks and track per-chunk progress (AC-6) ---------------
            for chunk_index, chunk_text in enumerate(chunks):
                embedding = (
                    embeddings[chunk_index]
                    if chunk_index < len(embeddings)
                    else None
                )
                store_fn(file_path, folder_name, chunk_text, embedding, chunk_index)
                tracker.update_chunks_done(
                    folder_name, file_path, chunk_index + 1
                )

            # ---- Transition to done (AC-2) --------------------------------------
            tracker.set_file_done(folder_name, file_path, chunks_done=total_chunks)

        except Exception as exc:
            # AC-5: persist error message; re-raise for parallel_ingestor error_count.
            error_msg = str(exc)[:1024]  # guard against excessively long messages
            try:
                tracker.set_file_error(
                    folder_name, file_path, error_message=error_msg
                )
            except Exception as db_exc:
                # Disk-full or DB corruption during error recording (edge case).
                logger.warning(
                    "State write failed while recording error for %r: %s",
                    file_path,
                    db_exc,
                )
            raise  # re-raise so parallel_ingestor can increment error_count

    return ingest_file
