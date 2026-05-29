"""
test_file_ingestor.py — Unit tests for backend/file_ingestor.py (US_016).

All tests use a real SQLite database in a pytest tmp_path directory.
No ML models, no network, no Docker required.

Coverage:
  TC-001  compute_file_hash: known content matches expected SHA-256
  TC-002  compute_file_hash: empty file equals well-known empty hash
  TC-003  should_skip_file: True when done row + same hash exists
  TC-004  should_skip_file: False when done row hash differs
  TC-005  should_skip_file: False when no state row exists
  TC-006  ingest_file success: state transitions to done with correct counts
  TC-007  ingest_file success: total_chunks matches parse result
  TC-008  ingest_file success: store_fn called once per chunk
  TC-009  skip already-done same hash: parse_and_chunk_fn not called
  TC-010  reprocess when hash differs: file re-processed and done again
  TC-011  AC-4: in_progress row reset to pending before processing
  TC-012  AC-4: reset only once per folder per closure instance
  TC-013  AC-5: parse exception → state='error', error_message set
  TC-014  AC-5: exception is re-raised after state update
  TC-015  AC-5: store_fn exception → state='error' on failing chunk
  TC-016  edge: missing file → FileNotFoundError + state='error'
  TC-017  edge: zero-chunk file → state='done', chunks_done=0
  TC-018  edge: error row from previous run is re-processed
  TC-019  set_file_error stores error_message in DB
  TC-020  reset_in_progress_to_pending returns count of reset rows
  TC-021  update_total_chunks persists new total
  TC-022  update_chunks_done persists new count
"""

import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from file_ingestor import (
    compute_file_hash,
    make_file_ingestor,
    should_skip_file,
)
from state_tracker import StateTracker


# ---------------------------------------------------------------------------
# Helpers / constants
# ---------------------------------------------------------------------------

_FOLDER = "test_folder"
_KNOWN_SHA256_EMPTY = (
    "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
)


def _read_state(tracker: StateTracker, folder: str, file_path: str) -> dict:
    """Return the ingestion_state row as a dict, or {} if absent."""
    import sqlite3

    conn = sqlite3.connect(tracker._get_db_path())
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(
            "SELECT * FROM ingestion_state WHERE folder_name=? AND file_path=?;",
            (folder, file_path),
        )
        row = cur.fetchone()
        return dict(row) if row else {}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def tmp_db(tmp_path):
    """Return a StateTracker backed by a fresh per-test SQLite file."""
    return StateTracker(db_path=str(tmp_path / "state.db"))


@pytest.fixture()
def real_file(tmp_path):
    """Return the path of a small temp file with known ASCII content."""
    p = tmp_path / "sample.txt"
    p.write_bytes(b"hello world")
    return str(p)


# ---------------------------------------------------------------------------
# TC-001 / TC-002 — compute_file_hash
# ---------------------------------------------------------------------------


def test_compute_file_hash_known_content(tmp_path):
    """TC-001: SHA-256 of 'hello world' matches pre-computed digest."""
    f = tmp_path / "tc001.txt"
    f.write_bytes(b"hello world")
    expected = hashlib.sha256(b"hello world").hexdigest()
    assert compute_file_hash(str(f)) == expected


def test_compute_file_hash_empty_file(tmp_path):
    """TC-002: SHA-256 of an empty file equals the well-known empty hash."""
    f = tmp_path / "empty.bin"
    f.write_bytes(b"")
    assert compute_file_hash(str(f)) == _KNOWN_SHA256_EMPTY


# ---------------------------------------------------------------------------
# TC-003 / TC-004 / TC-005 — should_skip_file
# ---------------------------------------------------------------------------


def test_should_skip_when_done_same_hash(tmp_db, real_file):
    """TC-003: Returns True when a done row with the matching hash exists."""
    file_hash = compute_file_hash(real_file)
    tmp_db.upsert_file_state(_FOLDER, real_file, file_hash, total_chunks=1)
    tmp_db.set_file_in_progress(_FOLDER, real_file)
    tmp_db.set_file_done(_FOLDER, real_file, chunks_done=1)

    assert should_skip_file(real_file, _FOLDER, file_hash, tmp_db) is True


def test_should_not_skip_when_hash_differs(tmp_db, real_file):
    """TC-004: Returns False when the done row's hash does not match current hash."""
    file_hash = compute_file_hash(real_file)
    tmp_db.upsert_file_state(_FOLDER, real_file, "old_hash_aaa", total_chunks=1)
    tmp_db.set_file_in_progress(_FOLDER, real_file)
    tmp_db.set_file_done(_FOLDER, real_file, chunks_done=1)

    assert should_skip_file(real_file, _FOLDER, file_hash, tmp_db) is False


def test_should_not_skip_when_no_row(tmp_db, real_file):
    """TC-005: Returns False when there is no state row for the file."""
    file_hash = compute_file_hash(real_file)
    assert should_skip_file(real_file, _FOLDER, file_hash, tmp_db) is False


# ---------------------------------------------------------------------------
# TC-006 / TC-007 / TC-008 — success path
# ---------------------------------------------------------------------------


def test_ingest_file_success_transitions_to_done(tmp_db, real_file):
    """TC-006: After a successful call state row has status='done' and correct counts."""
    chunks = ["chunk_a", "chunk_b", "chunk_c"]
    embeddings = [[0.1] * 4, [0.2] * 4, [0.3] * 4]

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=lambda _: chunks,
        embed_fn=lambda _: embeddings,
        store_fn=lambda *_: None,
    )
    ingest(real_file, _FOLDER)

    row = _read_state(tmp_db, _FOLDER, real_file)
    assert row["status"] == "done"
    assert row["chunks_done"] == 3
    assert row["total_chunks"] == 3
    assert row["completed_at"] is not None


def test_ingest_file_sets_total_chunks_after_parse(tmp_db, real_file):
    """TC-007: total_chunks in state matches the count returned by parse_and_chunk_fn."""
    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=lambda _: ["a", "b"],
        embed_fn=lambda c: [[0.0]] * len(c),
        store_fn=lambda *_: None,
    )
    ingest(real_file, _FOLDER)

    row = _read_state(tmp_db, _FOLDER, real_file)
    assert row["total_chunks"] == 2


def test_ingest_file_store_fn_called_once_per_chunk(tmp_db, real_file):
    """TC-008: store_fn is invoked exactly once per chunk, with correct chunk_index."""
    calls = []

    def recording_store(fp, fn, text, emb, idx):
        calls.append((text, idx))

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=lambda _: ["x", "y", "z"],
        embed_fn=lambda c: [[0.0]] * len(c),
        store_fn=recording_store,
    )
    ingest(real_file, _FOLDER)

    assert len(calls) == 3
    assert calls[0] == ("x", 0)
    assert calls[1] == ("y", 1)
    assert calls[2] == ("z", 2)


# ---------------------------------------------------------------------------
# TC-009 / TC-010 — resume (AC-3)
# ---------------------------------------------------------------------------


def test_skip_already_done_same_hash(tmp_db, real_file):
    """TC-009: File already done with same hash → parse_and_chunk_fn never called."""
    parse_calls = []

    def counting_parse(fp):
        parse_calls.append(fp)
        return ["chunk"]

    file_hash = compute_file_hash(real_file)
    # Pre-seed a done row with the current hash.
    tmp_db.upsert_file_state(_FOLDER, real_file, file_hash, total_chunks=1)
    tmp_db.set_file_in_progress(_FOLDER, real_file)
    tmp_db.set_file_done(_FOLDER, real_file, chunks_done=1)

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=counting_parse,
        embed_fn=lambda c: [[0.0]] * len(c),
        store_fn=lambda *_: None,
    )
    ingest(real_file, _FOLDER)

    assert parse_calls == []


def test_reprocess_when_hash_differs(tmp_db, real_file):
    """TC-010: Done row with different hash → file re-processed, ends done."""
    # Pre-seed a done row with a stale hash.
    tmp_db.upsert_file_state(_FOLDER, real_file, "stale_hash_000", total_chunks=1)
    tmp_db.set_file_in_progress(_FOLDER, real_file)
    tmp_db.set_file_done(_FOLDER, real_file, chunks_done=1)

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=lambda _: ["new_chunk"],
        embed_fn=lambda c: [[0.0]] * len(c),
        store_fn=lambda *_: None,
    )
    ingest(real_file, _FOLDER)

    row = _read_state(tmp_db, _FOLDER, real_file)
    assert row["status"] == "done"
    assert row["chunks_done"] == 1


# ---------------------------------------------------------------------------
# TC-011 / TC-012 — AC-4 startup reset
# ---------------------------------------------------------------------------


def test_in_progress_reset_on_first_call_per_folder(tmp_db, real_file):
    """TC-011: A pre-seeded in_progress row is reset to pending before processing."""
    file_hash = compute_file_hash(real_file)
    # Simulate a previously interrupted run that left the row in_progress.
    tmp_db.upsert_file_state(_FOLDER, real_file, file_hash, total_chunks=0)
    tmp_db.set_file_in_progress(_FOLDER, real_file)

    # Verify row is in_progress before calling ingest.
    row_before = _read_state(tmp_db, _FOLDER, real_file)
    assert row_before["status"] == "in_progress"

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=lambda _: ["c"],
        embed_fn=lambda c: [[0.0]] * len(c),
        store_fn=lambda *_: None,
    )
    ingest(real_file, _FOLDER)

    row_after = _read_state(tmp_db, _FOLDER, real_file)
    assert row_after["status"] == "done"


def test_reset_only_once_per_folder_per_closure(tmp_db, real_file, tmp_path):
    """TC-012: The per-folder init block executes exactly once per closure."""
    reset_calls = []
    original_reset = tmp_db.reset_in_progress_to_pending

    def spy_reset(folder_name):
        reset_calls.append(folder_name)
        return original_reset(folder_name)

    tmp_db.reset_in_progress_to_pending = spy_reset

    # Create a second real file for the second call.
    second_file = str(tmp_path / "second.txt")
    with open(second_file, "wb") as fh:
        fh.write(b"second file content")

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=lambda _: [],
        embed_fn=lambda c: [],
        store_fn=lambda *_: None,
    )
    # Two calls for the same folder.
    ingest(real_file, _FOLDER)
    ingest(second_file, _FOLDER)

    # reset should be called only once for _FOLDER.
    assert reset_calls.count(_FOLDER) == 1


# ---------------------------------------------------------------------------
# TC-013 / TC-014 / TC-015 — AC-5 error isolation
# ---------------------------------------------------------------------------


def test_parse_exception_updates_state_to_error(tmp_db, real_file):
    """TC-013: When parse_and_chunk_fn raises, state becomes error with message."""

    def failing_parse(fp):
        raise ValueError("corrupt PDF")

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=failing_parse,
        embed_fn=lambda c: [],
        store_fn=lambda *_: None,
    )

    with pytest.raises(ValueError, match="corrupt PDF"):
        ingest(real_file, _FOLDER)

    row = _read_state(tmp_db, _FOLDER, real_file)
    assert row["status"] == "error"
    assert "corrupt PDF" in row["error_message"]


def test_exception_is_reraised_after_state_update(tmp_db, real_file):
    """TC-014: Exception propagates out of ingest_file (needed for error_count)."""

    def boom(_):
        raise RuntimeError("sudden failure")

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=boom,
        embed_fn=lambda c: [],
        store_fn=lambda *_: None,
    )

    with pytest.raises(RuntimeError):
        ingest(real_file, _FOLDER)


def test_store_exception_updates_state_to_error(tmp_db, real_file):
    """TC-015: store_fn raises on chunk 1 → state='error', exception re-raised."""
    call_count = [0]

    def failing_store(fp, fn, text, emb, idx):
        call_count[0] += 1
        if idx == 1:
            raise IOError("disk write failed")

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=lambda _: ["a", "b", "c"],
        embed_fn=lambda c: [[0.0]] * len(c),
        store_fn=failing_store,
    )

    with pytest.raises(IOError, match="disk write failed"):
        ingest(real_file, _FOLDER)

    row = _read_state(tmp_db, _FOLDER, real_file)
    assert row["status"] == "error"
    assert "disk write failed" in row["error_message"]
    # store_fn was called twice (chunk 0 succeeded, chunk 1 raised)
    assert call_count[0] == 2


# ---------------------------------------------------------------------------
# TC-016 / TC-017 / TC-018 — edge cases
# ---------------------------------------------------------------------------


def test_missing_file_raises_and_marks_error(tmp_db, tmp_path):
    """TC-016: Non-existent file → FileNotFoundError + state='error'."""
    ghost = str(tmp_path / "ghost.txt")  # does not exist

    ingest = make_file_ingestor(tracker=tmp_db)

    with pytest.raises(FileNotFoundError):
        ingest(ghost, _FOLDER)

    row = _read_state(tmp_db, _FOLDER, ghost)
    assert row["status"] == "error"
    assert row["error_message"] == "file_not_found"


def test_zero_chunk_file_transitions_to_done(tmp_db, real_file):
    """TC-017: Parse returns [] → status='done', chunks_done=0, total_chunks=0."""
    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=lambda _: [],
        embed_fn=lambda c: [],
        store_fn=lambda *_: None,
    )
    ingest(real_file, _FOLDER)

    row = _read_state(tmp_db, _FOLDER, real_file)
    assert row["status"] == "done"
    assert row["chunks_done"] == 0
    assert row["total_chunks"] == 0


def test_error_row_reprocessed_on_next_run(tmp_db, real_file):
    """TC-018: A file with status='error' from a previous run is re-processed."""
    file_hash = compute_file_hash(real_file)
    # Simulate a previous error row (same hash, but status=error).
    tmp_db.upsert_file_state(_FOLDER, real_file, file_hash, total_chunks=0)
    tmp_db.set_file_in_progress(_FOLDER, real_file)
    tmp_db.set_file_error(_FOLDER, real_file, error_message="transient error")

    row_before = _read_state(tmp_db, _FOLDER, real_file)
    assert row_before["status"] == "error"

    # The error row with SAME hash is NOT reset by upsert_file_state (hash unchanged).
    # But should_skip_file only skips 'done' rows, so the file is re-attempted.
    parse_calls = []

    def counting_parse(fp):
        parse_calls.append(fp)
        return ["chunk"]

    ingest = make_file_ingestor(
        tracker=tmp_db,
        parse_and_chunk_fn=counting_parse,
        embed_fn=lambda c: [[0.0]] * len(c),
        store_fn=lambda *_: None,
    )
    ingest(real_file, _FOLDER)

    # parse was called — file was re-processed.
    assert len(parse_calls) == 1
    row_after = _read_state(tmp_db, _FOLDER, real_file)
    assert row_after["status"] == "done"


# ---------------------------------------------------------------------------
# TC-019 / TC-020 / TC-021 / TC-022 — state_tracker extensions
# ---------------------------------------------------------------------------


def test_set_file_error_stores_message(tmp_db, real_file):
    """TC-019: set_file_error persists error_message in the DB row."""
    tmp_db.upsert_file_state(_FOLDER, real_file, "abc123", total_chunks=5)
    tmp_db.set_file_in_progress(_FOLDER, real_file)
    tmp_db.set_file_error(_FOLDER, real_file, error_message="something went wrong")

    row = _read_state(tmp_db, _FOLDER, real_file)
    assert row["status"] == "error"
    assert row["error_message"] == "something went wrong"


def test_reset_in_progress_returns_count(tmp_db, real_file, tmp_path):
    """TC-020: reset_in_progress_to_pending returns the count of rows reset."""
    second = str(tmp_path / "second.txt")
    with open(second, "wb") as fh:
        fh.write(b"second")

    # Seed two in_progress rows.
    for fp in (real_file, second):
        tmp_db.upsert_file_state(_FOLDER, fp, "hash_x", total_chunks=0)
        tmp_db.set_file_in_progress(_FOLDER, fp)

    count = tmp_db.reset_in_progress_to_pending(_FOLDER)
    assert count == 2

    # Calling again when no in_progress rows remain returns 0.
    assert tmp_db.reset_in_progress_to_pending(_FOLDER) == 0


def test_update_total_chunks_persists(tmp_db, real_file):
    """TC-021: update_total_chunks writes the new value to the DB."""
    tmp_db.upsert_file_state(_FOLDER, real_file, "h1", total_chunks=0)
    tmp_db.update_total_chunks(_FOLDER, real_file, 7)

    row = _read_state(tmp_db, _FOLDER, real_file)
    assert row["total_chunks"] == 7


def test_update_chunks_done_persists(tmp_db, real_file):
    """TC-022: update_chunks_done writes the new value to the DB."""
    tmp_db.upsert_file_state(_FOLDER, real_file, "h2", total_chunks=10)
    tmp_db.update_chunks_done(_FOLDER, real_file, 4)

    row = _read_state(tmp_db, _FOLDER, real_file)
    assert row["chunks_done"] == 4
