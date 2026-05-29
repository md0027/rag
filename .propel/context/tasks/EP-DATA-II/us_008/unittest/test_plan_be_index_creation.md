# Unit Test Plan — test_plan_be_index_creation.md

## Test File Location

`backend/tests/test_pgvector_indexes.py`

## Functions Under Test

`backend/pgvector_store.py`:
- `_SQL_HNSW` — module-level SQL template constant
- `_SQL_GIN` — module-level SQL template constant
- `_HNSW_M`, `_HNSW_EF_CONSTRUCTION` — HNSW parameter constants
- `PgVectorStore.create_indexes(folder_name)` — three-index DDL method

## Test Strategy

All `create_indexes` tests mock psycopg2 at the module boundary (same pattern as `test_pgvector_store.py` and `test_pgvector_upsert.py`). SQL template constant tests run without any mocking — they are pure string assertions.

Mock pattern:
- `@patch("pgvector_store.psycopg2.connect")`
- `@patch("pgvector_store.register_vector")`
- `_make_mock_conn()` helper returns `(mock_conn, mock_cur)`

SQL content assertions use a `_extract_identifiers(composed)` helper that inspects `psycopg2.sql.Identifier.strings` from the `Composed.seq` attribute — avoids needing a live connection to render the SQL string.

## Test Cases

### Group 1 — SQL template constant assertions (no mocking)

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-001 | `test_sql_hnsw_contains_hnsw_keyword` | `_SQL_HNSW` string | Contains `"hnsw"` |
| TC-002 | `test_sql_hnsw_contains_cosine_ops` | `_SQL_HNSW` string | Contains `"vector_cosine_ops"` |
| TC-003 | `test_sql_hnsw_contains_if_not_exists` | `_SQL_HNSW` string | Contains `"IF NOT EXISTS"` |
| TC-004 | `test_sql_hnsw_contains_m_param` | `_SQL_HNSW` string | Contains `f"m={_HNSW_M}"` (i.e. `"m=16"`) |
| TC-005 | `test_sql_hnsw_contains_ef_param` | `_SQL_HNSW` string | Contains `f"ef_construction={_HNSW_EF_CONSTRUCTION}"` |
| TC-006 | `test_sql_gin_contains_gin_keyword` | `_SQL_GIN` string | Contains `"gin"` |
| TC-007 | `test_sql_gin_contains_tsvector_expression` | `_SQL_GIN` string | Contains `"to_tsvector"` and `"chunk_text"` |
| TC-008 | `test_sql_gin_contains_if_not_exists` | `_SQL_GIN` string | Contains `"IF NOT EXISTS"` |

### Group 2 — `create_indexes` behaviour (mocked psycopg2)

| TC-ID | Test Name | Input / Precondition | Expected Outcome |
|-------|-----------|----------------------|------------------|
| TC-009 | `test_create_indexes_calls_execute_three_times` | Valid folder name | `cur.execute` called exactly 3 times |
| TC-010 | `test_create_indexes_commit_on_success` | Valid folder name | `conn.commit()` called once |
| TC-011 | `test_create_indexes_rollback_on_error` | `cur.execute` raises `psycopg2.Error` | `conn.rollback()` called; exception re-raised |
| TC-012 | `test_create_indexes_invalid_folder_raises` | Folder name `"123bad"` | `FolderNameError` raised before DB call |
| TC-013 | `test_create_indexes_text_table_identifier_in_first_call` | Folder name `"radiology"` | First `cur.execute` arg contains `"radiology_text_vectors"` identifier |
| TC-014 | `test_create_indexes_image_table_identifier_in_second_call` | Folder name `"radiology"` | Second `cur.execute` arg contains `"radiology_image_vectors"` identifier |
| TC-015 | `test_create_indexes_gin_uses_text_table` | Folder name `"radiology"` | Third `cur.execute` arg contains `"radiology_text_vectors"` identifier |

## Mock Helpers Required

```python
def _make_mock_conn():
    mock_cur = MagicMock()
    mock_cur.__enter__ = lambda s: mock_cur
    mock_cur.__exit__ = MagicMock(return_value=False)
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cur
    return mock_conn, mock_cur

def _extract_identifiers(composed) -> list[str]:
    """Extract all identifier strings from a psycopg2.sql.Composed object."""
    from psycopg2 import sql as psql
    result = []
    for part in composed.seq:
        if isinstance(part, psql.Identifier):
            result.extend(part.strings)
    return result
```

## Total Test Count

15 test cases

## Test File Naming

`backend/tests/test_pgvector_indexes.py`

## Dependencies

| Package | Version | Scope |
|---------|---------|-------|
| pytest | 8.3.0 | Test runner |
| unittest.mock | stdlib | Mocking |
| psycopg2 | 2.9.10 | sql.Composed inspection |
