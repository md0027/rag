# Task — task_001_be_pgvector_store

## Requirement Reference

- User Story: us_005
- Story Location: .propel/context/tasks/EP-DATA-I/us_005/us_005.md
- Acceptance Criteria:
  - AC-1: Creates `{folder_name}_text_vectors` (id BIGSERIAL PK, embedding vector(384), chunk_text TEXT NOT NULL, source_file TEXT NOT NULL, page_num INT, section TEXT, folder_name TEXT NOT NULL, file_hash TEXT, created_at TIMESTAMPTZ) and `{folder_name}_image_vectors` (id BIGSERIAL PK, embedding vector(512), image_path TEXT NOT NULL, source_file TEXT NOT NULL, page_num INT, folder_name TEXT NOT NULL, created_at TIMESTAMPTZ) tables
  - AC-2: Idempotent — CREATE TABLE IF NOT EXISTS; re-invocation for the same folder does not raise and leaves existing data intact
  - AC-3: `drop_folder_tables()` drops both tables, removing all data with no orphaned records
  - AC-4: On initialisation, verifies the pgvector extension (version ≥ 0.7) is installed; raises a clear error if not
  - AC-5: Each folder has its own pair of tables — no shared tables between folders (enforced by the naming convention)
- Edge Cases:
  - Folder names with special characters (spaces, hyphens, dots) are sanitized to safe PostgreSQL identifiers using alphanumeric + underscore only; a `FolderNameError` is raised for names that cannot be safely converted
  - DDL runs inside a transaction; a mid-DDL connection loss causes a rollback with no partial tables
  - Concurrent calls for the same folder name are safe — CREATE TABLE IF NOT EXISTS makes the second call a no-op

## Design References

| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |
| **Wireframe Status** | N/A |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | N/A |
| **Screen Spec** | N/A |
| **UXR Requirements** | N/A |
| **Design Tokens** | N/A |

## AI References

| Reference Type | Value |
|----------------|-------|
| **AI Impact** | No |
| **AIR Requirements** | N/A |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | N/A |

## Mobile References

| Reference Type | Value |
|----------------|-------|
| **Mobile Impact** | No |
| **Platform Target** | N/A |
| **Min OS Version** | N/A |
| **Mobile Framework** | N/A |

## Applicable Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |
| Database | PostgreSQL + pgvector | 16 / 0.7+ |
| Library | psycopg2-binary | 2.9.10 |
| Library | pgvector (Python) | 0.3.6 |

## Task Overview

Implement `backend/pgvector_store.py` — the central DDL module for the Radiology RAG vector storage layer. The module exposes a `PgVectorStore` class and a `sanitize_folder_name()` helper. `PgVectorStore` manages the per-folder table lifecycle: extension verification, table creation (CREATE TABLE IF NOT EXISTS), and table teardown (DROP TABLE IF EXISTS). All DDL runs within explicit psycopg2 transactions to guarantee atomicity. Dynamic identifier injection uses `psycopg2.sql.Identifier` for safe SQL composition (OWASP A03 / injection prevention).

## Dependent Tasks

- None — this is the first task for US_005 (pure DDL module; no upstream feature tasks required).

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/pgvector_store.py` | CREATE | New module: `PgVectorStore` class + `sanitize_folder_name()` + `FolderNameError` |
| `backend/requirements.txt` | No change | `psycopg2-binary` and `pgvector` already present |

## Implementation Plan

1. **`FolderNameError`** — define a custom exception subclassing `ValueError` for invalid folder names
2. **`sanitize_folder_name(folder_name)`** — lowercase, replace non-alphanumeric with `_`, collapse repeated `_`, strip, validate (not empty, not digit-start, max 49 chars); raise `FolderNameError` on failure
3. **`_parse_pgvector_version(version_str)`** — parse `"0.7.4"` → `(0, 7, 4)` for comparison; raise `ValueError` on malformed string
4. **`PgVectorStore.__init__` / `_connect`** — store DSN (fallback to `get_settings().database_url`); `_connect()` calls `psycopg2.connect` + `register_vector(conn)` and returns the connection
5. **`verify_pgvector_extension()`** — query `pg_extension` for `extname = 'vector'`; compare version tuple against `(0, 7, 0)`; raise `RuntimeError` on missing or outdated extension
6. **`ensure_tables(folder_name)`** — sanitize name; derive table identifiers; open connection; in a single transaction execute CREATE TABLE IF NOT EXISTS for both text and image tables using `psycopg2.sql.SQL` + `sql.Identifier`; commit; rollback + raise on any error
7. **`drop_folder_tables(folder_name)`** — sanitize name; derive table identifiers; open connection; in a single transaction execute DROP TABLE IF EXISTS for both tables; commit; rollback + raise on any error

## Current Project State

```
backend/
├── config.py               Settings (pydantic-settings, lru_cache)
├── main.py                 FastAPI app with CORS, router registration
├── requirements.txt        psycopg2-binary, pgvector already listed
├── requirements-test.txt   pytest, pytest-asyncio, httpx
├── Dockerfile
├── routers/
│   ├── chat.py
│   ├── folders.py
│   └── ingest.py
└── tests/
    ├── conftest.py
    ├── test_backend_skeleton.py
    ├── test_config.py
    ├── test_main_health.py
    └── test_repo_config.py
```

`pgvector_store.py` does not yet exist — CREATE.

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/pgvector_store.py` | Full module: `FolderNameError`, `sanitize_folder_name`, `_parse_pgvector_version`, `PgVectorStore` |

## External References

- psycopg2 `sql` module for safe identifier quoting: https://www.psycopg.org/docs/sql.html
- pgvector Python adapter (v0.3.x): https://github.com/pgvector/pgvector-python
- PostgreSQL `CREATE TABLE IF NOT EXISTS`: https://www.postgresql.org/docs/16/sql-createtable.html
- psycopg2 transaction management: https://www.psycopg.org/docs/connection.html#connection.autocommit

## Implementation Validation Strategy

- [ ] Unit tests pass (mocked psycopg2 — no live database required)
- [ ] `sanitize_folder_name` handles all documented edge cases
- [ ] `verify_pgvector_extension` raises on missing or outdated extension
- [ ] `ensure_tables` DDL contains all columns from AC-1 (verified by inspecting mock call args)
- [ ] `drop_folder_tables` drops both tables in one transaction

## Implementation Checklist

- [x] Define `FolderNameError` custom exception
- [x] Implement `sanitize_folder_name()` with all validation rules
- [x] Implement `_parse_pgvector_version()` helper
- [x] Implement `PgVectorStore._connect()` with `register_vector`
- [x] Implement `PgVectorStore.verify_pgvector_extension()` with version check
- [x] Implement `PgVectorStore.ensure_tables()` — CREATE TABLE IF NOT EXISTS both tables in one transaction using `psycopg2.sql.Identifier`
- [x] Implement `PgVectorStore.drop_folder_tables()` — DROP TABLE IF EXISTS both tables in one transaction
