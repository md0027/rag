# Test Plan — test_plan_be_file_ingestor (US_016)

## Test File

`backend/tests/test_file_ingestor.py`

## Fixtures

| Fixture | Scope | Description |
|---------|-------|-------------|
| `db_path` | function | `tmp_path / "state.db"` — real SQLite file, isolated per test |
| `tracker` | function | `StateTracker(db_path=str(db_path))` |
| `real_file` | function | `tmp_path / "doc.txt"` — small temp file with known content; used where a real file is required |
| `make_ingestor` | function | Helper that calls `make_file_ingestor(tracker, ...)` with controllable stubs |

## Test Cases

### `compute_file_hash`

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-001 | `test_compute_file_hash_known_content` | SHA-256 of a known 5-byte file matches a pre-computed digest. |
| TC-002 | `test_compute_file_hash_empty_file` | SHA-256 of an empty file equals the well-known empty-string hash. |

### `should_skip_file`

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-003 | `test_should_skip_when_done_same_hash` | Returns `True` when a `done` row with matching hash exists. |
| TC-004 | `test_should_not_skip_when_hash_differs` | Returns `False` when a `done` row exists but hash differs. |
| TC-005 | `test_should_not_skip_when_no_row` | Returns `False` for a file with no state row. |

### `make_file_ingestor` — state machine happy path

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-006 | `test_ingest_file_success_transitions_to_done` | After a successful call, state row has `status='done'`, `chunks_done=total_chunks`. |
| TC-007 | `test_ingest_file_sets_total_chunks_after_parse` | After success, `total_chunks` in state equals the number returned by `parse_and_chunk_fn`. |
| TC-008 | `test_ingest_file_updates_chunks_done_per_chunk` | `update_chunks_done` is called with incrementing values 1…N (via call recorder). |

### `make_file_ingestor` — resume (AC-3)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-009 | `test_skip_already_done_same_hash` | When a `done` row with the correct hash pre-exists, `ingest_file` returns without calling `parse_and_chunk_fn`. |
| TC-010 | `test_reprocess_when_hash_differs` | When a `done` row with a different hash pre-exists, `ingest_file` processes the file and the row transitions to `done` again. |

### `make_file_ingestor` — AC-4 startup reset

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-011 | `test_in_progress_reset_on_first_call_per_folder` | A pre-seeded `in_progress` row is reset to `pending` before processing. |
| TC-012 | `test_reset_only_once_per_folder_per_closure` | A second call for the same folder does NOT call `reset_in_progress_to_pending` again (verified via spy). |

### `make_file_ingestor` — AC-5 error isolation

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-013 | `test_parse_exception_updates_state_to_error` | When `parse_and_chunk_fn` raises, the state row has `status='error'` and `error_message` is set. |
| TC-014 | `test_exception_is_reraised_for_error_count` | The exception propagates out of `ingest_file` after state update (re-raise verified). |
| TC-015 | `test_store_exception_updates_state_to_error` | When `store_fn` raises on chunk 2 of 3, state is `error` and the exception is re-raised. |

### Edge cases

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-016 | `test_missing_file_raises_and_marks_error` | When the file does not exist, `FileNotFoundError` is raised and state row has `status='error'`, `error_message='file_not_found'`. |
| TC-017 | `test_zero_chunk_file_transitions_to_done` | When `parse_and_chunk_fn` returns `[]`, state transitions to `done` with `chunks_done=0` and `total_chunks=0`. |
| TC-018 | `test_error_row_reprocessed_on_next_run` | A file with `status='error'` from a previous run is re-processed on the next call. |

### `state_tracker` extensions

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-019 | `test_set_file_error_stores_message` | `set_file_error(folder, path, error_message="boom")` persists `error_message` in the row. |
| TC-020 | `test_reset_in_progress_returns_count` | `reset_in_progress_to_pending` returns the number of rows it reset. |
| TC-021 | `test_update_total_chunks_persists` | `update_total_chunks(folder, path, 7)` makes the row reflect `total_chunks=7`. |
| TC-022 | `test_update_chunks_done_persists` | `update_chunks_done(folder, path, 4)` makes the row reflect `chunks_done=4`. |

## Test Environment Notes

- Uses **real SQLite** (`tmp_path`) — no mocking of `StateTracker`. Tests exercise actual SQL.
- `sys.path.insert(0, …)` at top of file to import `backend/` modules without install.
- No ML dependencies: all pipeline callables are Python lambdas / simple stubs.
- No network or Docker required.
