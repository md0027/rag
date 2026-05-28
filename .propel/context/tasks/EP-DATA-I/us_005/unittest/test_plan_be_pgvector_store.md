# Unit Test Plan - task_001_be_pgvector_store

## Requirement Reference

- **User Story**: us_005
- **Story Location**: .propel/context/tasks/EP-DATA-I/us_005/us_005.md
- **Layer**: BE (Python backend)
- **Related Test Plans**: None (single layer — no FE/DB components in this story)
- **Acceptance Criteria Covered**:
  - AC-1: Tables created with correct columns and types
  - AC-2: `ensure_tables` is idempotent (CREATE TABLE IF NOT EXISTS)
  - AC-3: `drop_folder_tables` drops both tables
  - AC-4: `verify_pgvector_extension` verifies pgvector ≥ 0.7 or raises
  - AC-5: Per-folder isolation via naming convention (inherent in table naming)

---

## Test Plan Overview

Tests validate `backend/pgvector_store.py` in full isolation from the database. `psycopg2.connect` and `pgvector.psycopg2.register_vector` are patched with `unittest.mock`. The DDL strings passed to `cur.execute()` are captured and asserted against expected column definitions and SQL keywords. Pure functions (`sanitize_folder_name`, `_parse_pgvector_version`) are tested without any mocking.

---

## Dependent Tasks

- task_001_be_pgvector_store.md — implementation must exist before tests can be written.

---

## Components Under Test

| Component | Type | File Path | Responsibilities |
|-----------|------|-----------|-----------------|
| `sanitize_folder_name` | function | `backend/pgvector_store.py` | Converts raw folder names to safe PostgreSQL identifiers |
| `FolderNameError` | exception class | `backend/pgvector_store.py` | Custom ValueError for invalid folder names |
| `_parse_pgvector_version` | function | `backend/pgvector_store.py` | Parses version strings to comparable tuples |
| `PgVectorStore.verify_pgvector_extension` | method | `backend/pgvector_store.py` | Asserts pgvector ≥ 0.7 is installed |
| `PgVectorStore.ensure_tables` | method | `backend/pgvector_store.py` | CREATE TABLE IF NOT EXISTS for both tables |
| `PgVectorStore.drop_folder_tables` | method | `backend/pgvector_store.py` | DROP TABLE IF EXISTS for both tables |

---

## Test Cases

**Before writing test cases — full test list:**

| Test-ID | Summary | Type |
|---------|---------|------|
| TC-001 | sanitize simple alphanumeric name unchanged | positive |
| TC-002 | sanitize name with spaces | positive |
| TC-003 | sanitize name with hyphens | positive |
| TC-004 | sanitize name with dots | positive |
| TC-005 | sanitize name with mixed special characters | positive |
| TC-006 | sanitize raises on empty string | negative |
| TC-007 | sanitize raises on whitespace-only string | negative |
| TC-008 | sanitize raises on all-symbol string (no alphanumeric) | negative |
| TC-009 | sanitize raises on digit-start result | negative |
| TC-010 | sanitize raises on name exceeding 49 chars after sanitization | negative |
| TC-011 | `_parse_pgvector_version` parses valid string | positive |
| TC-012 | `_parse_pgvector_version` raises on malformed string | negative |
| TC-013 | `verify_pgvector_extension` passes for version 0.7.4 | positive |
| TC-014 | `verify_pgvector_extension` raises RuntimeError when extension not installed | negative |
| TC-015 | `verify_pgvector_extension` raises RuntimeError for version 0.6.0 | negative |
| TC-016 | `ensure_tables` executes DDL for both tables and commits | positive |
| TC-017 | `ensure_tables` DDL contains all required columns for text table | positive |
| TC-018 | `ensure_tables` DDL contains all required columns for image table | positive |
| TC-019 | `ensure_tables` rolls back and raises on database error | error |
| TC-020 | `drop_folder_tables` executes DROP for both tables and commits | positive |
| TC-021 | `drop_folder_tables` rolls back and raises on database error | error |
| EC-001 | `ensure_tables` with invalid folder name raises FolderNameError before DB call | edge_case |
| EC-002 | `drop_folder_tables` with invalid folder name raises FolderNameError before DB call | edge_case |

**Expanded test cases:**

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-001 | positive | Simple name unchanged | `"chest_xrays"` | `sanitize_folder_name` called | Returns `"chest_xrays"` | `== "chest_xrays"` |
| TC-002 | positive | Spaces → underscores | `"Chest Xrays"` | `sanitize_folder_name` called | Returns `"chest_xrays"` | `== "chest_xrays"` |
| TC-003 | positive | Hyphens → underscores | `"chest-xrays-2024"` | `sanitize_folder_name` called | Returns `"chest_xrays_2024"` | `== "chest_xrays_2024"` |
| TC-004 | positive | Dots → underscores | `"chest.xrays.v2"` | `sanitize_folder_name` called | Returns `"chest_xrays_v2"` | `== "chest_xrays_v2"` |
| TC-005 | positive | Mixed specials collapsed | `"Chest Xrays (2024)!"` | `sanitize_folder_name` called | Returns `"chest_xrays_2024"` | `== "chest_xrays_2024"` |
| TC-006 | negative | Empty string | `""` | `sanitize_folder_name` called | Raises `FolderNameError` | `pytest.raises(FolderNameError)` |
| TC-007 | negative | Whitespace-only | `"   "` | `sanitize_folder_name` called | Raises `FolderNameError` | `pytest.raises(FolderNameError)` |
| TC-008 | negative | All special chars | `"!!!---"` | `sanitize_folder_name` called | Raises `FolderNameError` | `pytest.raises(FolderNameError)` |
| TC-009 | negative | Digit-leading result | `"123folder"` | `sanitize_folder_name` called | Raises `FolderNameError` | `pytest.raises(FolderNameError)` |
| TC-010 | negative | Name too long | `"a" * 50` | `sanitize_folder_name` called | Raises `FolderNameError` | `pytest.raises(FolderNameError)` |
| TC-011 | positive | Valid version string | `"0.7.4"` | `_parse_pgvector_version` called | Returns `(0, 7, 4)` | `== (0, 7, 4)` |
| TC-012 | negative | Malformed version string | `"not-a-version"` | `_parse_pgvector_version` called | Raises `ValueError` | `pytest.raises(ValueError)` |
| TC-013 | positive | pgvector 0.7.4 installed | Mock returns `("0.7.4",)` | `verify_pgvector_extension` called | No exception raised | No assertion error |
| TC-014 | negative | Extension not installed | Mock returns `None` | `verify_pgvector_extension` called | Raises `RuntimeError` with "not installed" | `"not installed" in str(exc)` |
| TC-015 | negative | Extension too old | Mock returns `("0.6.0",)` | `verify_pgvector_extension` called | Raises `RuntimeError` with version info | `pytest.raises(RuntimeError)` |
| TC-016 | positive | DDL executed for both tables | Fresh mock connection | `ensure_tables("chest")` called | `cur.execute` called twice, `conn.commit` called once | `execute.call_count == 2`, `commit.assert_called_once()` |
| TC-017 | positive | Text table DDL correct | Fresh mock connection | `ensure_tables("chest")` called | First execute call SQL contains all 9 text columns | Substring checks on SQL string |
| TC-018 | positive | Image table DDL correct | Fresh mock connection | `ensure_tables("chest")` called | Second execute call SQL contains all 7 image columns | Substring checks on SQL string |
| TC-019 | error | DB error triggers rollback | Mock `cur.execute` raises `psycopg2.Error` | `ensure_tables("chest")` called | `conn.rollback` called; exception propagates | `rollback.assert_called_once()`; `pytest.raises` |
| TC-020 | positive | DROP executed for both tables | Fresh mock connection | `drop_folder_tables("chest")` called | `cur.execute` called twice, `conn.commit` called once | `execute.call_count == 2`, `commit.assert_called_once()` |
| TC-021 | error | DB error triggers rollback | Mock `cur.execute` raises `psycopg2.Error` | `drop_folder_tables("chest")` called | `conn.rollback` called; exception propagates | `rollback.assert_called_once()`; `pytest.raises` |
| EC-001 | edge_case | Invalid name — no DB call | `"123bad"` | `ensure_tables` called | `FolderNameError` raised before `psycopg2.connect` called | `connect.assert_not_called()` |
| EC-002 | edge_case | Invalid name — no DB call | `"!!!"` | `drop_folder_tables` called | `FolderNameError` raised before `psycopg2.connect` called | `connect.assert_not_called()` |

---

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/tests/test_pgvector_store.py` | 23 test cases covering all AC + edge cases |

---

## Mocking Strategy

| Dependency | Mock Type | Mock Behavior | Return Value |
|------------|-----------|---------------|--------------|
| `psycopg2.connect` | `@patch("pgvector_store.psycopg2.connect")` | Returns mock connection | `MagicMock()` connection |
| `register_vector` | `@patch("pgvector_store.register_vector")` | No-op | `None` |
| `conn.cursor()` | `MagicMock` context manager | Returns mock cursor | `mock_cursor` via `__enter__` |
| `conn.commit` | `MagicMock` | Track calls | — |
| `conn.rollback` | `MagicMock` | Track calls | — |
| `conn.close` | `MagicMock` | Track calls | — |
| `cur.execute` | `MagicMock` | Capture SQL args | — |
| `cur.fetchone` | `MagicMock` | Return version row | `("0.7.4",)` or `None` |

---

## Test Data

| Scenario | Input | Expected Output |
|----------|-------|-----------------|
| Simple name | `"chest_xrays"` | `"chest_xrays"` |
| Spaces | `"Chest Xrays"` | `"chest_xrays"` |
| Hyphens | `"chest-xrays-2024"` | `"chest_xrays_2024"` |
| Dots | `"chest.xrays.v2"` | `"chest_xrays_v2"` |
| Mixed | `"Chest Xrays (2024)!"` | `"chest_xrays_2024"` |
| Empty | `""` | `FolderNameError` |
| All symbols | `"!!!---"` | `FolderNameError` |
| Digit-start | `"123folder"` | `FolderNameError` |
| Too long | `"a" * 50` | `FolderNameError` |
| pgvector OK | mock returns `("0.7.4",)` | No exception |
| No extension | mock returns `None` | `RuntimeError` |
| Old version | mock returns `("0.6.0",)` | `RuntimeError` |

---

## Test Commands

- **Run all US_005 tests**: `pytest tests/test_pgvector_store.py -v`
- **Run with coverage**: `pytest tests/test_pgvector_store.py -v --cov=pgvector_store --cov-report=term-missing`
- **Run single test**: `pytest tests/test_pgvector_store.py::test_sanitize_simple_name -v`
- **Run in Docker**: `docker-compose run --rm backend sh -c "pip install -r requirements-test.txt && pytest tests/test_pgvector_store.py -v"`

---

## Coverage Target

- **Line Coverage**: 95%+
- **Branch Coverage**: 85%+
- **Critical Paths**: `sanitize_folder_name` (all 4 guard clauses), `verify_pgvector_extension` (found / not-found / outdated), `ensure_tables` (happy path + rollback), `drop_folder_tables` (happy path + rollback)

---

## Documentation References

- **pytest docs**: https://docs.pytest.org/en/stable/ (pytest 8.x)
- **unittest.mock**: https://docs.python.org/3/library/unittest.mock.html
- **Project test patterns**: `backend/tests/test_config.py` — monkeypatch, parametrize, `pytest.raises`

---

## Implementation Checklist

- [x] Create `backend/tests/test_pgvector_store.py`
- [x] Set up mock helpers: `_make_mock_conn()` for reusable mocked psycopg2 connection
- [x] Implement `sanitize_folder_name` tests (TC-001 through TC-010)
- [x] Implement `_parse_pgvector_version` tests (TC-011, TC-012)
- [x] Implement `verify_pgvector_extension` tests (TC-013 through TC-015)
- [x] Implement `ensure_tables` tests (TC-016 through TC-019)
- [x] Implement `drop_folder_tables` tests (TC-020, TC-021)
- [x] Implement edge case tests (EC-001, EC-002)
- [ ] Run and confirm all 23 tests pass with ≥ 95% line coverage
