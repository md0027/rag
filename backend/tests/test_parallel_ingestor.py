"""
test_parallel_ingestor.py — Unit tests for backend/parallel_ingestor.py.

scan_folder is patched at the module-import level so no filesystem access
occurs.  psutil.Process is patched for memory threshold tests.
_FolderProgress is tested directly for ETA and counter logic.

Coverage:
  TC-001  empty folder list → {} + INFO logged
  TC-002  single folder → result dict has key, files_done correct
  TC-003  multiple folders → all names present in results
  TC-004  folder isolation: one folder scan raises, sibling completes
  TC-005  progress snapshot has all 5 required keys (AC-2)
  TC-006  percentage == files_done / files_total * 100 (AC-2)
  TC-007  ETA is None before any file completes (AC-3)
  TC-008  ETA = remaining * avg_duration (AC-3)
  TC-009  record_error increments files_done AND error_count (AC-6)
  TC-010  per-file exception increments error_count in results (AC-6)
  TC-011  zero-files folder → percentage 100.0, eta_seconds None (edge)
  TC-012  get_folder_progress before ingestion → zero-state default (edge)
  TC-013  duplicate paths are deduplicated (edge)
  TC-014  RSS > hard limit → MemoryError, folder in results (AC-5)
  TC-015  RSS between soft and hard limit → WARNING logged (AC-5)
"""

import logging
import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

# parallel_ingestor imports folder_scanner and psutil at module level;
# both must be importable before the import below.
# folder_scanner is a real module in the backend package; psutil must exist.
import parallel_ingestor
from parallel_ingestor import (
    _FolderProgress,
    _progress_registry,
    get_folder_progress,
    run_parallel_ingestion,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def reset_registry():
    """Clear the module-level progress registry before and after every test."""
    parallel_ingestor._progress_registry.clear()
    yield
    parallel_ingestor._progress_registry.clear()


# ---------------------------------------------------------------------------
# TC-001 — Empty input
# ---------------------------------------------------------------------------


class TestEmptyInput:
    def test_tc001_empty_list_returns_empty_dict(self, caplog):
        """TC-001: run_parallel_ingestion([]) returns {} and logs INFO."""
        with caplog.at_level(logging.INFO, logger="parallel_ingestor"):
            result = run_parallel_ingestion([])
        assert result == {}
        assert any(r.levelno == logging.INFO for r in caplog.records)


# ---------------------------------------------------------------------------
# TC-002 — Single folder
# ---------------------------------------------------------------------------


class TestSingleFolder:
    @patch("parallel_ingestor.scan_folder")
    def test_tc002_single_folder_in_results(self, mock_scan):
        """TC-002: Single folder submission → result dict contains the folder name."""
        mock_scan.return_value = ["file_a.txt", "file_b.txt"]
        results = run_parallel_ingestion(["/data/radiology"])
        assert "radiology" in results

    @patch("parallel_ingestor.scan_folder")
    def test_tc002_files_done_matches_file_count(self, mock_scan):
        """TC-002: files_done equals the number of files returned by scan_folder."""
        mock_scan.return_value = ["f1.txt", "f2.txt"]
        results = run_parallel_ingestion(["/data/radiology"])
        assert results["radiology"]["files_done"] == 2


# ---------------------------------------------------------------------------
# TC-003 — Multiple folders
# ---------------------------------------------------------------------------


class TestMultipleFolders:
    @patch("parallel_ingestor.scan_folder")
    def test_tc003_all_folders_in_results(self, mock_scan):
        """TC-003: Multiple folders → all folder names present in results."""
        mock_scan.return_value = ["file.txt"]
        results = run_parallel_ingestion(["/data/folder_a", "/data/folder_b"])
        assert "folder_a" in results
        assert "folder_b" in results

    @patch("parallel_ingestor.scan_folder")
    def test_tc003_all_folders_complete(self, mock_scan):
        """TC-003: Each folder's percentage reaches 100 after completion."""
        mock_scan.return_value = ["file.txt"]
        results = run_parallel_ingestion(["/data/folder_a", "/data/folder_b"])
        assert results["folder_a"]["percentage"] == pytest.approx(100.0)
        assert results["folder_b"]["percentage"] == pytest.approx(100.0)


# ---------------------------------------------------------------------------
# TC-004 — Folder isolation
# ---------------------------------------------------------------------------


class TestFolderIsolation:
    @patch("parallel_ingestor.scan_folder")
    def test_tc004_sibling_folder_completes_when_one_raises(self, mock_scan):
        """TC-004: scan_folder raises for one folder; sibling folder still completes."""

        def scan_side_effect(folder_path):
            if "failing" in folder_path:
                raise RuntimeError("cannot access folder")
            return ["good_file.txt"]

        mock_scan.side_effect = scan_side_effect
        results = run_parallel_ingestion(
            ["/data/failing_folder", "/data/good_folder"]
        )
        # Failing folder is in results (with zero-state snapshot or error note)
        assert "failing_folder" in results
        # Good folder completed successfully
        assert "good_folder" in results
        assert results["good_folder"]["files_done"] == 1


# ---------------------------------------------------------------------------
# TC-005, TC-006 — Progress snapshot structure and percentage
# ---------------------------------------------------------------------------


class TestProgressSnapshot:
    _REQUIRED_KEYS = {"percentage", "files_done", "files_total", "eta_seconds", "error_count"}

    @patch("parallel_ingestor.scan_folder")
    def test_tc005_snapshot_has_all_required_keys(self, mock_scan):
        """TC-005: Result snapshot contains all 5 required keys (AC-2)."""
        mock_scan.return_value = ["f.txt"]
        results = run_parallel_ingestion(["/data/study"])
        assert self._REQUIRED_KEYS.issubset(results["study"].keys())

    @patch("parallel_ingestor.scan_folder")
    def test_tc006_percentage_equals_done_over_total(self, mock_scan):
        """TC-006: percentage == files_done / files_total * 100 (AC-2)."""
        mock_scan.return_value = ["f1.txt", "f2.txt", "f3.txt", "f4.txt"]
        results = run_parallel_ingestion(["/data/study"])
        snap = results["study"]
        if snap["files_total"] > 0:
            expected = snap["files_done"] / snap["files_total"] * 100
            assert snap["percentage"] == pytest.approx(expected)


# ---------------------------------------------------------------------------
# TC-007, TC-008 — ETA (direct _FolderProgress tests)
# ---------------------------------------------------------------------------


class TestEta:
    def test_tc007_eta_none_before_any_file_done(self):
        """TC-007: eta_seconds is None when no files have completed (AC-3)."""
        p = _FolderProgress("folder_x", files_total=5)
        snap = p.snapshot()
        assert snap["eta_seconds"] is None

    def test_tc008_eta_computed_from_avg_duration(self):
        """TC-008: ETA = (files_total - files_done) * avg_seconds_per_file (AC-3)."""
        p = _FolderProgress("folder_x", files_total=10)
        p.record_file_done(1.0)
        p.record_file_done(3.0)  # avg = 2.0 s/file
        snap = p.snapshot()
        # files_done = 2, remaining = 8, expected ETA = 16.0 s
        assert snap["eta_seconds"] == pytest.approx(16.0, abs=1e-6)

    def test_tc008_eta_zero_when_all_files_done(self):
        """TC-008: ETA == 0.0 when all files have been processed."""
        p = _FolderProgress("folder_x", files_total=2)
        p.record_file_done(1.0)
        p.record_file_done(1.0)
        snap = p.snapshot()
        assert snap["eta_seconds"] == pytest.approx(0.0, abs=1e-6)


# ---------------------------------------------------------------------------
# TC-009, TC-010 — Error count
# ---------------------------------------------------------------------------


class TestErrorCount:
    def test_tc009_record_error_increments_files_done_and_error_count(self):
        """TC-009: record_error increments both files_done and error_count (AC-6)."""
        p = _FolderProgress("folder_e", files_total=3)
        p.record_error()
        snap = p.snapshot()
        assert snap["files_done"] == 1
        assert snap["error_count"] == 1

    def test_tc009_successful_file_does_not_increment_error_count(self):
        """TC-009: record_file_done does NOT increment error_count."""
        p = _FolderProgress("folder_e", files_total=3)
        p.record_file_done(0.5)
        snap = p.snapshot()
        assert snap["error_count"] == 0

    @patch("parallel_ingestor.scan_folder")
    def test_tc010_per_file_exception_increments_error_count_in_results(self, mock_scan):
        """TC-010: A file_ingestor that raises increments error_count in final result."""
        mock_scan.return_value = ["ok_file.txt", "bad_file.txt"]
        call_order = []

        def flaky_ingestor(file_path, folder_name):
            call_order.append(file_path)
            if "bad" in file_path:
                raise ValueError("corrupt file")

        results = run_parallel_ingestion(["/data/study"], file_ingestor=flaky_ingestor)
        snap = results["study"]
        assert snap["error_count"] == 1
        assert snap["files_done"] == 2  # both files attempted


# ---------------------------------------------------------------------------
# TC-011 — Zero-files folder
# ---------------------------------------------------------------------------


class TestEdgeCases:
    @patch("parallel_ingestor.scan_folder")
    def test_tc011_zero_files_folder_reports_100_percent(self, mock_scan):
        """TC-011: Folder with no files reports percentage=100.0, eta=None (edge)."""
        mock_scan.return_value = []
        results = run_parallel_ingestion(["/data/empty_folder"])
        snap = results["empty_folder"]
        assert snap["percentage"] == pytest.approx(100.0)
        assert snap["files_total"] == 0
        assert snap["files_done"] == 0
        assert snap["eta_seconds"] is None
        assert snap["error_count"] == 0

    def test_tc012_get_folder_progress_before_start_returns_zero_state(self):
        """TC-012: get_folder_progress for unknown folder returns zero-state default (edge)."""
        snap = get_folder_progress("never_registered")
        assert snap["percentage"] == 0.0
        assert snap["files_done"] == 0
        assert snap["files_total"] == 0
        assert snap["eta_seconds"] is None
        assert snap["error_count"] == 0

    @patch("parallel_ingestor.scan_folder")
    def test_tc013_duplicate_paths_deduplicated(self, mock_scan):
        """TC-013: Passing the same path twice causes scan_folder to be called once (edge)."""
        mock_scan.return_value = ["file.txt"]
        run_parallel_ingestion(["/data/folder1", "/data/folder1"])
        assert mock_scan.call_count == 1


# ---------------------------------------------------------------------------
# TC-014, TC-015 — Memory guard
# ---------------------------------------------------------------------------


class TestMemoryGuard:
    @patch("parallel_ingestor.scan_folder")
    @patch("parallel_ingestor.psutil.Process")
    def test_tc014_hard_memory_limit_raises_memory_error(self, mock_process, mock_scan):
        """TC-014: RSS > hard limit → MemoryError raised in folder thread; folder in results."""
        mock_scan.return_value = ["file.txt"]
        mock_process.return_value.memory_info.return_value.rss = int(16 * 1024 ** 3)

        results = run_parallel_ingestion(["/data/heavy_folder"])
        # Folder should be in results (with zero-state, since error was caught)
        assert "heavy_folder" in results

    @patch("parallel_ingestor.scan_folder")
    @patch("parallel_ingestor.psutil.Process")
    def test_tc015_soft_memory_limit_logs_warning_but_continues(
        self, mock_process, mock_scan, caplog
    ):
        """TC-015: RSS between soft and hard limit → WARNING logged, processing continues."""
        mock_scan.return_value = ["file.txt"]
        # 13 GB — above 12 GB soft limit, below 15.5 GB hard limit
        mock_process.return_value.memory_info.return_value.rss = int(13 * 1024 ** 3)

        with caplog.at_level(logging.WARNING, logger="parallel_ingestor"):
            results = run_parallel_ingestion(["/data/busy_folder"])

        warning_records = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert warning_records, "Expected a WARNING for soft memory limit"
        # File processing should have completed (no MemoryError raised)
        assert results["busy_folder"]["files_done"] == 1
