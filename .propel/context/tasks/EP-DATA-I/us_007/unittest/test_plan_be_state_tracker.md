# Unit Test Plan — test_plan_be_state_tracker.md

## Test File Location

`backend/tests/test_state_tracker.py`

## Functions Under Test

`backend/state_tracker.py`:
- `_compute_folder_stats(folder_path)` — file system stats helper
- `StateTracker.init_schema()` — table creation
- `StateTracker.register_folder(name, path)` — folder registry insert
- `StateTracker.update_folder_status(name, status)` — folder status update
- `StateTracker.get_folders()` — folder registry query
- `StateTracker.upsert_file_state(folder_name, file_path, file_hash, total_chunks)` — hash-aware upsert
- `StateTracker.set_file_in_progress(folder_name, file_path)` — status transition
- `StateTracker.set_file_done(folder_name, file_path, chunks_done)` — status transition
- `StateTracker.set_file_error(folder_name, file_path)` — status transition
- `StateTracker.get_done_files(folder_name)` — resume-safe query

## Test Strategy

All tests use **real SQLite files** in pytest's `tmp_path` fixture — no mocking required. This gives confidence in the actual SQL, constraints, and WAL mode behaviour without an external service.

Each test receives a fresh `StateTracker(db_path=str(tmp_path / "test.db"))` to guarantee full isolation.

## Test Cases

### Group 1 — `_compute_folder_stats`

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-001 | `test_compute_folder_stats_counts_files` | `tmp_path` with 3 files | Returns `file_count=3` |
| TC-002 | `test_compute_folder_stats_sums_sizes` | `tmp_path` with files of known sizes | Returns correct `size_bytes` total |
| TC-003 | `test_compute_folder_stats_empty_dir` | Empty directory | Returns `(0, 0)` |

### Group 2 — `init_schema`

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-004 | `test_init_schema_creates_ingestion_state_table` | Fresh DB | `ingestion_state` table exists |
| TC-005 | `test_init_schema_creates_registered_folders_table` | Fresh DB | `registered_folders` table exists |
| TC-006 | `test_init_schema_is_idempotent` | Call `init_schema()` twice | No error; tables still exist |

### Group 3 — `register_folder`

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-007 | `test_register_folder_inserts_record` | Fresh DB, valid path | Record appears in `registered_folders` |
| TC-008 | `test_register_folder_sets_pending_status` | Register a folder | `index_status='pending'` |
| TC-009 | `test_register_folder_computes_file_count` | Dir with 2 files | `file_count=2` |
| TC-010 | `test_register_folder_sets_created_at` | Register a folder | `created_at` is a non-empty ISO-8601 string |
| TC-011 | `test_register_folder_duplicate_raises` | Register same name twice | `FolderAlreadyRegisteredError` on second call |

### Group 4 — `update_folder_status` / `get_folders`

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-012 | `test_update_folder_status_changes_status` | Registered folder; call with "indexing" | `index_status='indexing'` in DB |
| TC-013 | `test_update_folder_status_invalid_raises` | Call with `"unknown"` | `ValueError` raised |
| TC-014 | `test_get_folders_returns_all` | 2 registered folders | `get_folders()` returns list of length 2 |

### Group 5 — `upsert_file_state`

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-015 | `test_upsert_file_state_inserts_pending` | No prior record | Record inserted with `status='pending'` |
| TC-016 | `test_upsert_file_state_same_hash_no_reset` | Record with hash "A" and status "done"; upsert with same hash "A" | Record unchanged (`status='done'`) |
| TC-017 | `test_upsert_file_state_different_hash_resets` | Record with hash "A" and status "done"; upsert with hash "B" | Record reset to `status='pending'`, timestamps cleared |

### Group 6 — Status transitions

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-018 | `test_set_file_in_progress_updates_status` | Pending record | `status='in_progress'` |
| TC-019 | `test_set_file_in_progress_sets_started_at` | Pending record | `started_at` is non-empty ISO-8601 |
| TC-020 | `test_set_file_done_updates_status` | In-progress record | `status='done'` |
| TC-021 | `test_set_file_done_updates_chunks_done` | In-progress record | `chunks_done=7` when called with 7 |
| TC-022 | `test_set_file_done_sets_completed_at` | In-progress record | `completed_at` is non-empty |
| TC-023 | `test_set_file_error_updates_status` | In-progress record | `status='error'` |

### Group 7 — `get_done_files`

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-024 | `test_get_done_files_returns_done_records` | 1 done + 1 pending record | Returns list with 1 element |
| TC-025 | `test_get_done_files_empty_for_no_done` | 2 pending records | Returns empty list |
| TC-026 | `test_get_done_files_isolated_by_folder` | done records in 2 different folders | Only returns records for queried folder |

### Group 8 — Edge case: DB auto-creation

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-027 | `test_db_file_created_on_first_access` | Non-existent path | DB file exists after `StateTracker()` construction |

## Total Test Count

27 test cases

## Test File Naming

`backend/tests/test_state_tracker.py`

## Fixtures

```python
@pytest.fixture
def tracker(tmp_path):
    return StateTracker(db_path=str(tmp_path / "test_state.db"))

@pytest.fixture
def populated_tracker(tmp_path):
    """Tracker with one registered folder and one pending file."""
    t = StateTracker(db_path=str(tmp_path / "test_state.db"))
    t.register_folder("radiology", str(tmp_path / "scans"))
    t.upsert_file_state("radiology", "/scans/file.pdf", "hash_a", 5)
    return t
```

## Dependencies

| Package | Version | Scope |
|---------|---------|-------|
| pytest | 8.3.0 | Test runner |
| sqlite3 | stdlib | Real SQLite in `tmp_path` |
