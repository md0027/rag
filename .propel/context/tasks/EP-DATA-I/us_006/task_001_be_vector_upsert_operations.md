# Task — task_001_be_vector_upsert_operations

## Requirement Reference

- User Story: us_006
- Story Location: .propel/context/tasks/EP-DATA-I/us_006/us_006.md
- Acceptance Criteria:
  - AC-1: `upsert_text_vectors()` inserts a record into `{folder_name}_text_vectors` with all metadata populated: embedding (vector(384)), chunk_text, source_file, page_num, section, folder_name, file_hash, created_at
  - AC-2: `upsert_image_vectors()` inserts a record into `{folder_name}_image_vectors` with all metadata populated: embedding (vector(512)), image_path, source_file, page_num, folder_name, created_at
  - AC-3: If file SHA-256 hash matches the stored "done" state, upsert is skipped entirely (caller uses `compute_file_hash()` to check before calling upsert)
  - AC-4: If file hash differs (modified file), existing records for that source_file are deleted and new records are inserted (DELETE + INSERT in single transaction)
  - AC-5: All chunks for a single file are inserted in one database transaction — either all succeed or none are stored
- Edge Cases:
  - Wrong-dimensionality embedding (e.g. 256d instead of 384d) raises a `psycopg2.Error` from the DB constraint — caught and logged by caller
  - File unreadable during `compute_file_hash()` raises `IOError` — caller marks file status "error"
  - Empty records list passed to upsert → returns 0 immediately without opening a DB connection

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

Extend `backend/pgvector_store.py` (created in US_005) with upsert capabilities for the Radiology RAG ingestion pipeline. Add two dataclasses (`TextVectorRecord`, `ImageVectorRecord`) for type-safe record passing, a `compute_file_hash()` utility for SHA-256 deduplication, and two `PgVectorStore` methods (`upsert_text_vectors`, `upsert_image_vectors`) that atomically replace a file's existing records and insert the new batch. Uses `psycopg2.extras.execute_values` for efficient batch INSERT and `psycopg2.sql.Identifier` for safe table-name injection.

## Dependent Tasks

- task_001_be_pgvector_store.md (US_005) — per-folder tables must exist before upsert can run.

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/pgvector_store.py` | MODIFY | Add imports, `TextVectorRecord`, `ImageVectorRecord`, `compute_file_hash`, `upsert_text_vectors`, `upsert_image_vectors` |

## Implementation Plan

1. **New imports** — add `hashlib`, `dataclasses`, `psycopg2.extras`, `Sequence` from typing to existing imports
2. **`TextVectorRecord` dataclass** — fields: `embedding` (List[float]), `chunk_text`, `source_file`, `folder_name`, `file_hash` (required); `page_num`, `section` (optional, default None)
3. **`ImageVectorRecord` dataclass** — fields: `embedding` (List[float]), `image_path`, `source_file`, `folder_name` (required); `page_num` (optional, default None)
4. **`compute_file_hash(file_path)`** — reads file in 64 KB chunks via `hashlib.sha256`, returns lowercase hex digest; raises `IOError` on unreadable file (caller's responsibility to handle)
5. **`PgVectorStore.upsert_text_vectors(folder_name, source_file, records)`** — sanitize name; open connection; in single transaction: `DELETE FROM ... WHERE source_file=%s AND folder_name=%s`, then `execute_values` batch INSERT with all metadata columns; commit; rollback+raise on error; return row count
6. **`PgVectorStore.upsert_image_vectors(folder_name, source_file, records)`** — same pattern as (5) for image table

## Current Project State

```
backend/
├── pgvector_store.py   ← MODIFY (add upsert operations)
├── config.py
├── main.py
├── requirements.txt    (no new deps needed)
└── tests/
    ├── test_pgvector_store.py   (US_005 tests)
    └── test_pgvector_upsert.py  ← CREATE (US_006 tests)
```

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | `backend/pgvector_store.py` | Add imports, 2 dataclasses, `compute_file_hash`, 2 upsert methods |

## External References

- `psycopg2.extras.execute_values`: https://www.psycopg.org/docs/extras.html#psycopg2.extras.execute_values
- `psycopg2.sql.Composed.as_string`: https://www.psycopg.org/docs/sql.html#psycopg2.sql.Composable.as_string
- Python `hashlib` SHA-256: https://docs.python.org/3/library/hashlib.html

## Implementation Validation Strategy

- [ ] Unit tests pass (mocked psycopg2 — no live database)
- [ ] `upsert_text_vectors` verify DELETE is called before execute_values
- [ ] `upsert_image_vectors` verify DELETE is called before execute_values
- [ ] Both upsert methods rollback and re-raise on DB error
- [ ] `compute_file_hash` returns consistent 64-char hex digest for same file

## Implementation Checklist

- [ ] Add `hashlib`, `dataclasses`, `psycopg2.extras`, `Sequence` imports to `pgvector_store.py`
- [ ] Add `TextVectorRecord` dataclass
- [ ] Add `ImageVectorRecord` dataclass
- [ ] Implement `compute_file_hash(file_path)` standalone function
- [ ] Implement `PgVectorStore.upsert_text_vectors()` with DELETE+INSERT in single transaction
- [ ] Implement `PgVectorStore.upsert_image_vectors()` with DELETE+INSERT in single transaction
