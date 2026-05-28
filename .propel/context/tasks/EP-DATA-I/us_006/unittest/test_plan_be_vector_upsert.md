# Unit Test Plan — test_plan_be_vector_upsert.md

## Test File Location

`backend/tests/test_pgvector_upsert.py`

## Function Under Test

`backend/pgvector_store.py`:
- `compute_file_hash(file_path)` — standalone SHA-256 hash utility
- `PgVectorStore.upsert_text_vectors(folder_name, source_file, records)` — batch text upsert
- `PgVectorStore.upsert_image_vectors(folder_name, source_file, records)` — batch image upsert

## Test Strategy

All tests are **unit tests with mocked database connections** — no live PostgreSQL instance required.

Mock pattern (same as `test_pgvector_store.py`):
- `@patch("pgvector_store.psycopg2.connect")` — prevents real DB connections
- `@patch("pgvector_store.register_vector")` — prevents type-adapter registration call
- `@patch("pgvector_store.psycopg2.extras.execute_values")` — intercepts batch INSERT calls
- `_make_mock_conn()` helper builds a fully-stubbed connection/cursor mock

For `compute_file_hash`, use `unittest.mock.mock_open` to simulate file reads without real files.

## Test Cases

### Group 1 — `compute_file_hash`

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-001 | `test_compute_file_hash_returns_hex_digest` | `mock_open` yields known bytes | Returns 64-char lowercase hex SHA-256 digest |
| TC-002 | `test_compute_file_hash_consistent_same_content` | Same mock bytes called twice | Both calls return identical digest |
| TC-003 | `test_compute_file_hash_ioerror_on_missing_file` | `open` raises `IOError` | `IOError` propagates to caller |

### Group 2 — `upsert_text_vectors` (happy path & AC coverage)

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-004 | `test_upsert_text_vectors_returns_record_count` | 3 `TextVectorRecord` objects | Returns `3` |
| TC-005 | `test_upsert_text_vectors_delete_called_before_insert` | 2 records | `cursor.execute` (DELETE) is called before `execute_values` |
| TC-006 | `test_upsert_text_vectors_delete_uses_source_file_and_folder` | 1 record, known source_file and folder_name | `cursor.execute` args contain `source_file` and `folder_name` values |
| TC-007 | `test_upsert_text_vectors_execute_values_called_with_rows` | 2 records | `execute_values` called once; `argslist` has 2 tuples |
| TC-008 | `test_upsert_text_vectors_commit_called_on_success` | 1 record | `conn.commit()` called exactly once |
| TC-009 | `test_upsert_text_vectors_empty_records_returns_zero` | Empty list | Returns `0` without calling `psycopg2.connect` |
| TC-010 | `test_upsert_text_vectors_rollback_on_db_error` | `execute_values` raises `psycopg2.Error` | `conn.rollback()` called; exception re-raised |
| TC-011 | `test_upsert_text_vectors_invalid_folder_name_raises` | Folder name `"123bad"` (digit-leading after sanitize) | `FolderNameError` raised before any DB call |

### Group 3 — `upsert_image_vectors` (happy path & error coverage)

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-012 | `test_upsert_image_vectors_returns_record_count` | 2 `ImageVectorRecord` objects | Returns `2` |
| TC-013 | `test_upsert_image_vectors_delete_called_before_insert` | 2 records | DELETE cursor call precedes `execute_values` call |
| TC-014 | `test_upsert_image_vectors_execute_values_called_with_rows` | 2 records | `execute_values` argslist has 2 tuples |
| TC-015 | `test_upsert_image_vectors_commit_called_on_success` | 1 record | `conn.commit()` called exactly once |
| TC-016 | `test_upsert_image_vectors_empty_records_returns_zero` | Empty list | Returns `0` without opening DB connection |
| TC-017 | `test_upsert_image_vectors_rollback_on_db_error` | `execute_values` raises `psycopg2.Error` | `conn.rollback()` called; exception re-raised |

## Mock Helpers Required

```python
def _make_mock_conn():
    mock_cur = MagicMock()
    mock_cur.__enter__ = lambda s: mock_cur
    mock_cur.__exit__ = MagicMock(return_value=False)
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cur
    return mock_conn, mock_cur
```

## Total Test Count

17 test cases

## Test File Naming

`backend/tests/test_pgvector_upsert.py`

## Dependencies

| Package | Version | Scope |
|---------|---------|-------|
| pytest | 8.3.0 | Test runner |
| unittest.mock | stdlib | Mocking |
