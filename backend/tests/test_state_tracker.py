"""
test_state_tracker.py — Unit tests for US_007 SQLite state tracker.

Tests cover:
  - _compute_folder_stats()            (TC-001..TC-003)
  - StateTracker.init_schema()         (TC-004..TC-006)
  - StateTracker.register_folder()     (TC-007..TC-011)
  - StateTracker.update_folder_status() / get_folders()  (TC-012..TC-014)
  - StateTracker.upsert_file_state()   (TC-015..TC-017)
  - Status transitions                 (TC-018..TC-023)
  - StateTracker.get_done_files()      (TC-024..TC-026)
  - DB auto-creation edge case         (TC-027)

All tests use a real SQLite database in pytest's tmp_path fixture.
No mocking is required — sqlite3 is stdlib and fully in-process.
"""

import sqlite3

import pytest

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from state_tracker import (
    FolderAlreadyRegisteredError,
    StateTracker,
    _compute_folder_stats,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def tracker(tmp_path):
    """Fresh StateTracker backed by a temporary SQLite file."""
    return StateTracker(db_path=str(tmp_path / "test_state.db"))


@pytest.fixture
def tracker_with_folder(tmp_path):
    """Tracker with one registered folder (no files inside)."""
    t = StateTracker(db_path=str(tmp_path / "test_state.db"))
    folder = tmp_path / "scans"
    folder.mkdir()
    t.register_folder("radiology", str(folder))
    return t, str(folder)


@pytest.fixture
def tracker_with_file(tmp_path):
    """Tracker with one registered folder and one pending file record."""
    t = StateTracker(db_path=str(tmp_path / "test_state.db"))
    folder = tmp_path / "scans"
    folder.mkdir()
    t.register_folder("radiology", str(folder))
    t.upsert_file_state("radiology", "/scans/report.pdf", "hash_a", total_chunks=5)
    return t


# ---------------------------------------------------------------------------
# Group 1 — _compute_folder_stats
# ---------------------------------------------------------------------------


class TestComputeFolderStats:
    def test_compute_folder_stats_counts_files(self, tmp_path):
        """TC-001: Counts all files recursively."""
        (tmp_path / "a.txt").write_bytes(b"x")
        (tmp_path / "b.txt").write_bytes(b"x")
        sub = tmp_path / "sub"
        sub.mkdir()
        (sub / "c.txt").write_bytes(b"x")

        _size, count = _compute_folder_stats(str(tmp_path))
        assert count == 3

    def test_compute_folder_stats_sums_sizes(self, tmp_path):
        """TC-002: Sums file sizes across all files."""
        (tmp_path / "a.txt").write_bytes(b"hello")   # 5 bytes
        (tmp_path / "b.txt").write_bytes(b"world!")  # 6 bytes

        size, _count = _compute_folder_stats(str(tmp_path))
        assert size == 11

    def test_compute_folder_stats_empty_dir(self, tmp_path):
        """TC-003: Returns (0, 0) for an empty directory."""
        empty = tmp_path / "empty"
        empty.mkdir()
        assert _compute_folder_stats(str(empty)) == (0, 0)


# ---------------------------------------------------------------------------
# Group 2 — init_schema
# ---------------------------------------------------------------------------


class TestInitSchema:
    def _table_exists(self, db_path: str, table_name: str) -> bool:
        conn = sqlite3.connect(db_path)
        try:
            cur = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?;",
                (table_name,),
            )
            return cur.fetchone() is not None
        finally:
            conn.close()

    def test_init_schema_creates_ingestion_state_table(self, tmp_path):
        """TC-004: ingestion_state table created on first init."""
        db = str(tmp_path / "s.db")
        StateTracker(db_path=db)
        assert self._table_exists(db, "ingestion_state")

    def test_init_schema_creates_registered_folders_table(self, tmp_path):
        """TC-005: registered_folders table created on first init."""
        db = str(tmp_path / "s.db")
        StateTracker(db_path=db)
        assert self._table_exists(db, "registered_folders")

    def test_init_schema_is_idempotent(self, tmp_path):
        """TC-006: Calling init_schema() twice raises no error."""
        db = str(tmp_path / "s.db")
        t = StateTracker(db_path=db)
        t.init_schema()  # second call — must not raise
        assert self._table_exists(db, "ingestion_state")


# ---------------------------------------------------------------------------
# Group 3 — register_folder
# ---------------------------------------------------------------------------


class TestRegisterFolder:
    def test_register_folder_inserts_record(self, tracker, tmp_path):
        """TC-007: Record appears in registered_folders after registration."""
        folder = tmp_path / "docs"
        folder.mkdir()
        tracker.register_folder("docs", str(folder))

        folders = tracker.get_folders()
        assert any(f["name"] == "docs" for f in folders)

    def test_register_folder_sets_pending_status(self, tracker, tmp_path):
        """TC-008: index_status is 'pending' after registration."""
        folder = tmp_path / "docs"
        folder.mkdir()
        tracker.register_folder("docs", str(folder))

        folders = tracker.get_folders()
        record = next(f for f in folders if f["name"] == "docs")
        assert record["index_status"] == "pending"

    def test_register_folder_computes_file_count(self, tracker, tmp_path):
        """TC-009: file_count reflects actual files in the directory."""
        folder = tmp_path / "batch"
        folder.mkdir()
        (folder / "img1.dcm").write_bytes(b"0")
        (folder / "img2.dcm").write_bytes(b"0")
        tracker.register_folder("batch", str(folder))

        folders = tracker.get_folders()
        record = next(f for f in folders if f["name"] == "batch")
        assert record["file_count"] == 2

    def test_register_folder_sets_created_at(self, tracker, tmp_path):
        """TC-010: created_at is a non-empty ISO-8601 string."""
        folder = tmp_path / "ts"
        folder.mkdir()
        tracker.register_folder("ts", str(folder))

        folders = tracker.get_folders()
        record = next(f for f in folders if f["name"] == "ts")
        assert record["created_at"] and "T" in record["created_at"]

    def test_register_folder_duplicate_raises(self, tracker, tmp_path):
        """TC-011: FolderAlreadyRegisteredError on duplicate name."""
        folder = tmp_path / "dup"
        folder.mkdir()
        tracker.register_folder("dup", str(folder))

        with pytest.raises(FolderAlreadyRegisteredError):
            tracker.register_folder("dup", str(folder))


# ---------------------------------------------------------------------------
# Group 4 — update_folder_status / get_folders
# ---------------------------------------------------------------------------


class TestFolderStatus:
    def test_update_folder_status_changes_status(self, tracker_with_folder):
        """TC-012: index_status updated correctly."""
        tracker, _path = tracker_with_folder
        tracker.update_folder_status("radiology", "indexing")

        folders = tracker.get_folders()
        record = next(f for f in folders if f["name"] == "radiology")
        assert record["index_status"] == "indexing"

    def test_update_folder_status_invalid_raises(self, tracker_with_folder):
        """TC-013: ValueError for unknown status string."""
        tracker, _path = tracker_with_folder
        with pytest.raises(ValueError):
            tracker.update_folder_status("radiology", "unknown_status")

    def test_get_folders_returns_all(self, tmp_path):
        """TC-014: get_folders returns one entry per registered folder."""
        t = StateTracker(db_path=str(tmp_path / "s.db"))
        (tmp_path / "a").mkdir()
        (tmp_path / "b").mkdir()
        t.register_folder("folder_a", str(tmp_path / "a"))
        t.register_folder("folder_b", str(tmp_path / "b"))

        folders = t.get_folders()
        names = {f["name"] for f in folders}
        assert {"folder_a", "folder_b"} == names


# ---------------------------------------------------------------------------
# Group 5 — upsert_file_state
# ---------------------------------------------------------------------------


class TestUpsertFileState:
    def _fetch_file(self, tracker: StateTracker, folder: str, path: str) -> dict | None:
        """Helper: directly query a single ingestion_state row."""
        conn = sqlite3.connect(tracker._get_db_path())
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.execute(
                "SELECT * FROM ingestion_state WHERE folder_name=? AND file_path=?;",
                (folder, path),
            )
            row = cur.fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def test_upsert_file_state_inserts_pending(self, tracker):
        """TC-015: New file inserted with status='pending'."""
        tracker.upsert_file_state("radiology", "/f/a.pdf", "abc", 3)
        row = self._fetch_file(tracker, "radiology", "/f/a.pdf")
        assert row is not None
        assert row["status"] == "pending"

    def test_upsert_file_state_same_hash_no_reset(self, tracker):
        """TC-016: Same hash leaves an existing 'done' record unchanged."""
        tracker.upsert_file_state("radiology", "/f/a.pdf", "abc", 3)
        tracker.set_file_in_progress("radiology", "/f/a.pdf")
        tracker.set_file_done("radiology", "/f/a.pdf", 3)

        # Upsert again with same hash — must not reset to pending
        tracker.upsert_file_state("radiology", "/f/a.pdf", "abc", 3)
        row = self._fetch_file(tracker, "radiology", "/f/a.pdf")
        assert row["status"] == "done"

    def test_upsert_file_state_different_hash_resets(self, tracker):
        """TC-017: Changed hash resets record to 'pending' and clears timestamps."""
        tracker.upsert_file_state("radiology", "/f/a.pdf", "hash_a", 3)
        tracker.set_file_in_progress("radiology", "/f/a.pdf")
        tracker.set_file_done("radiology", "/f/a.pdf", 3)

        # Different hash → should reset
        tracker.upsert_file_state("radiology", "/f/a.pdf", "hash_b", 5)
        row = self._fetch_file(tracker, "radiology", "/f/a.pdf")
        assert row["status"] == "pending"
        assert row["file_hash"] == "hash_b"
        assert row["started_at"] is None
        assert row["completed_at"] is None


# ---------------------------------------------------------------------------
# Group 6 — Status transitions
# ---------------------------------------------------------------------------


class TestStatusTransitions:
    def test_set_file_in_progress_updates_status(self, tracker_with_file):
        """TC-018: Status becomes 'in_progress' after transition."""
        tracker_with_file.set_file_in_progress("radiology", "/scans/report.pdf")
        rows = tracker_with_file.get_done_files("radiology")
        # Still not done — query via sqlite directly
        conn = sqlite3.connect(tracker_with_file._get_db_path())
        conn.row_factory = sqlite3.Row
        try:
            row = dict(conn.execute(
                "SELECT status FROM ingestion_state WHERE file_path='/scans/report.pdf';"
            ).fetchone())
        finally:
            conn.close()
        assert row["status"] == "in_progress"

    def test_set_file_in_progress_sets_started_at(self, tracker_with_file):
        """TC-019: started_at is set to a non-empty ISO-8601 string."""
        tracker_with_file.set_file_in_progress("radiology", "/scans/report.pdf")
        conn = sqlite3.connect(tracker_with_file._get_db_path())
        conn.row_factory = sqlite3.Row
        try:
            row = dict(conn.execute(
                "SELECT started_at FROM ingestion_state WHERE file_path='/scans/report.pdf';"
            ).fetchone())
        finally:
            conn.close()
        assert row["started_at"] and "T" in row["started_at"]

    def test_set_file_done_updates_status(self, tracker_with_file):
        """TC-020: Status becomes 'done' after set_file_done."""
        tracker_with_file.set_file_in_progress("radiology", "/scans/report.pdf")
        tracker_with_file.set_file_done("radiology", "/scans/report.pdf", 7)
        done = tracker_with_file.get_done_files("radiology")
        assert len(done) == 1
        assert done[0]["status"] == "done"

    def test_set_file_done_updates_chunks_done(self, tracker_with_file):
        """TC-021: chunks_done reflects the count passed to set_file_done."""
        tracker_with_file.set_file_done("radiology", "/scans/report.pdf", 7)
        done = tracker_with_file.get_done_files("radiology")
        assert done[0]["chunks_done"] == 7

    def test_set_file_done_sets_completed_at(self, tracker_with_file):
        """TC-022: completed_at is set to a non-empty ISO-8601 string."""
        tracker_with_file.set_file_done("radiology", "/scans/report.pdf", 5)
        done = tracker_with_file.get_done_files("radiology")
        assert done[0]["completed_at"] and "T" in done[0]["completed_at"]

    def test_set_file_error_updates_status(self, tracker_with_file):
        """TC-023: Status becomes 'error' after set_file_error."""
        tracker_with_file.set_file_in_progress("radiology", "/scans/report.pdf")
        tracker_with_file.set_file_error("radiology", "/scans/report.pdf")
        conn = sqlite3.connect(tracker_with_file._get_db_path())
        conn.row_factory = sqlite3.Row
        try:
            row = dict(conn.execute(
                "SELECT status FROM ingestion_state WHERE file_path='/scans/report.pdf';"
            ).fetchone())
        finally:
            conn.close()
        assert row["status"] == "error"


# ---------------------------------------------------------------------------
# Group 7 — get_done_files
# ---------------------------------------------------------------------------


class TestGetDoneFiles:
    def test_get_done_files_returns_done_records(self, tracker):
        """TC-024: Only 'done' records are returned."""
        tracker.upsert_file_state("rad", "/f/done.pdf", "h1", 3)
        tracker.set_file_done("rad", "/f/done.pdf", 3)
        tracker.upsert_file_state("rad", "/f/pending.pdf", "h2", 2)

        done = tracker.get_done_files("rad")
        assert len(done) == 1
        assert done[0]["file_path"] == "/f/done.pdf"

    def test_get_done_files_empty_for_no_done(self, tracker):
        """TC-025: Empty list when no files are done."""
        tracker.upsert_file_state("rad", "/f/a.pdf", "h1", 1)
        tracker.upsert_file_state("rad", "/f/b.pdf", "h2", 1)
        assert tracker.get_done_files("rad") == []

    def test_get_done_files_isolated_by_folder(self, tracker):
        """TC-026: Done files from a different folder are not returned."""
        tracker.upsert_file_state("folder_a", "/a/f.pdf", "h1", 1)
        tracker.set_file_done("folder_a", "/a/f.pdf", 1)
        tracker.upsert_file_state("folder_b", "/b/f.pdf", "h2", 1)
        tracker.set_file_done("folder_b", "/b/f.pdf", 1)

        done = tracker.get_done_files("folder_a")
        assert all(r["folder_name"] == "folder_a" for r in done)
        assert len(done) == 1


# ---------------------------------------------------------------------------
# Group 8 — DB auto-creation
# ---------------------------------------------------------------------------


class TestDbAutoCreation:
    def test_db_file_created_on_first_access(self, tmp_path):
        """TC-027: SQLite file is created when StateTracker is constructed."""
        db_path = str(tmp_path / "subdir" / "state.db")
        assert not os.path.exists(db_path)

        StateTracker(db_path=db_path)

        assert os.path.exists(db_path)
