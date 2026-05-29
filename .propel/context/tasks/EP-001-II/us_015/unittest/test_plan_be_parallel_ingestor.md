# Test Plan — test_plan_be_parallel_ingestor

## Module Under Test

`backend/parallel_ingestor.py`

## Approach

- `scan_folder` is patched via `@patch("parallel_ingestor.scan_folder")` (module-level import target).
- `psutil.Process` is patched via `@patch("parallel_ingestor.psutil.Process")` for memory tests.
- Per-file processing uses simple spy/mock callables passed as `file_ingestor`.
- `_progress_registry` is cleared in an `autouse` fixture between tests.
- `_FolderProgress` is tested directly for ETA and counter logic without running the full executor.

---

## `reset_registry` Fixture (autouse)

Clears `parallel_ingestor._progress_registry` before and after every test.

---

## Test Cases

| ID | Class | Description | Covers |
|----|-------|-------------|--------|
| TC-001 | `TestEmptyInput` | `run_parallel_ingestion([])` → `{}`, INFO logged | Edge: empty list |
| TC-002 | `TestSingleFolder` | Single folder → result dict has correct key and `files_done == 2` | AC-1, AC-2 |
| TC-003 | `TestMultipleFolders` | Two folders → both names in results, both complete | AC-1 |
| TC-004 | `TestFolderIsolation` | One folder scan raises RuntimeError → sibling folder still completes | AC-4 |
| TC-005 | `TestProgressSnapshot` | Snapshot has all 5 required keys | AC-2 |
| TC-006 | `TestProgressSnapshot` | `percentage == files_done / files_total * 100` | AC-2 |
| TC-007 | `TestEta` | `_FolderProgress.snapshot()` ETA is None before any file done | AC-3 |
| TC-008 | `TestEta` | ETA = `remaining * avg_duration` after 2 files complete | AC-3 |
| TC-009 | `TestErrorCount` | `record_error()` increments `error_count` and `files_done` | AC-6 |
| TC-010 | `TestErrorCount` | Per-file exception in `run_parallel_ingestion` increments error count | AC-6 |
| TC-011 | `TestEdgeCases` | Zero-files folder → `percentage == 100.0`, `eta_seconds is None` | Edge |
| TC-012 | `TestEdgeCases` | `get_folder_progress` before any ingestion → zero-state default | Edge |
| TC-013 | `TestEdgeCases` | Duplicate paths → `scan_folder` called exactly once | Edge: dedup |
| TC-014 | `TestMemoryGuard` | RSS > hard limit → `MemoryError` raised; folder marked in results | AC-5 |
| TC-015 | `TestMemoryGuard` | RSS between soft and hard limit → WARNING logged, files still process | AC-5 |

---

## Scenarios

### TC-004 Folder Isolation
`mock_scan.side_effect` raises `RuntimeError` for `"failing_folder"` and
returns `["file.txt"]` for `"good_folder"`.  After `run_parallel_ingestion`,
`results["good_folder"]["files_done"] == 1` and `results` contains
`"failing_folder"` key with the zero-state default.

### TC-009 / TC-010 Error Count
TC-009: `_FolderProgress.record_error()` → `files_done == 1`, `error_count == 1`, `files_total` unchanged.
TC-010: Pass a `file_ingestor` that raises for one of two files; mock scan returns 2 paths.  Verify `results[folder]["error_count"] == 1` and `results[folder]["files_done"] == 2`.

### TC-013 Dedup
Pass `["/data/folder1", "/data/folder1"]` (same path twice).  Verify
`mock_scan.call_count == 1`.

### TC-014/015 Memory
Mock `psutil.Process().memory_info().rss`:
- TC-014: Return `int(16 * 1024**3)` → `_check_memory` raises `MemoryError`; folder result in `results` dict.
- TC-015: Return `int(13 * 1024**3)` (above soft, below hard) → WARNING in caplog; all files complete.

---

## Constraints

- `scan_folder` must be mocked to avoid filesystem access.
- `_progress_registry` must be reset between tests.
- Direct `_FolderProgress` unit tests (TC-007, TC-008, TC-009) bypass the executor.
- File: `backend/tests/test_parallel_ingestor.py`.
