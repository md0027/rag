# Task — task_001_be_index_creation

## Requirement Reference

- User Story: us_008
- Story Location: .propel/context/tasks/EP-DATA-II/us_008/us_008.md
- Acceptance Criteria:
  - AC-1: `create_indexes()` creates HNSW index on `{folder_name}_text_vectors.embedding` using `vector_cosine_ops`, `m=16`, `ef_construction=64`
  - AC-2: `create_indexes()` creates HNSW index on `{folder_name}_image_vectors.embedding` using same parameters
  - AC-3: `create_indexes()` creates GIN index on `{folder_name}_text_vectors.chunk_text` using `to_tsvector('english', chunk_text)`
  - AC-4: All DDL uses `CREATE INDEX IF NOT EXISTS` — idempotent; repeated calls produce no error and no duplicate indexes
  - AC-5: No manual migration needed — `create_indexes()` is called programmatically at ingestion time after `ensure_tables()`
  - AC-6: HNSW with m=16 ef_construction=64 targets ≤500ms similarity search at 500K vectors
- Edge Cases:
  - Empty table: PostgreSQL creates the index successfully on an empty table
  - Connection drop mid-creation: all 3 DDL statements run in one transaction; partial creation rolled back
  - Concurrent creation: `CREATE INDEX IF NOT EXISTS` is idempotent — no duplicate index created
  - pgvector < 0.5 (no HNSW): existing `verify_pgvector_extension()` already requires ≥ 0.7; no additional check needed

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

## Task Overview

Extend `backend/pgvector_store.py` with a `create_indexes(folder_name)` method that atomically creates three indexes for a folder's vector tables: two HNSW indexes (text and image embeddings) and one GIN full-text index (text chunk_text column). All DDL uses `CREATE INDEX IF NOT EXISTS` for idempotency and `psycopg2.sql.Identifier` for injection-safe identifier substitution. HNSW parameters are defined as named module constants for maintainability.

## Dependent Tasks

- task_001_be_pgvector_store.md (US_005) — tables must exist before indexes can be created
- task_001_be_vector_upsert.md (US_006) — establishes established the module patterns this task follows

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/pgvector_store.py` | MODIFY | Add constants, SQL templates, `create_indexes()` method |

## Implementation Plan

1. **Module docstring** — add DR-007, DR-008, DR-010, FR-017, FR-018 to traceability section
2. **`_HNSW_M: int = 16`** and **`_HNSW_EF_CONSTRUCTION: int = 64`** — named constants after `_FOLDER_NAME_MAX_LEN`
3. **`_SQL_HNSW: str`** — f-string template: `CREATE INDEX IF NOT EXISTS {idx} ON {tbl} USING hnsw (embedding vector_cosine_ops) WITH (m=16, ef_construction=64);` (integers embedded from constants at module load)
4. **`_SQL_GIN: str`** — literal template: `CREATE INDEX IF NOT EXISTS {idx} ON {tbl} USING gin (to_tsvector('english', chunk_text));`
5. **`PgVectorStore.create_indexes(folder_name)`** — sanitize name; derive 3 index names (`{safe}_text_emb_idx`, `{safe}_img_emb_idx`, `{safe}_text_gin_idx`, all ≤ 62 chars); open connection; execute 3 DDL statements in one transaction; commit; rollback+raise on error

## Index Name Convention

| Index | Name Pattern | Max Length |
|-------|--------------|------------|
| Text HNSW | `{safe_name}_text_emb_idx` | 49 + 13 = 62 ≤ 63 ✓ |
| Image HNSW | `{safe_name}_img_emb_idx` | 49 + 12 = 61 ≤ 63 ✓ |
| Text GIN | `{safe_name}_text_gin_idx` | 49 + 13 = 62 ≤ 63 ✓ |

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | `backend/pgvector_store.py` | Add constants, SQL templates, `create_indexes()` |

## Implementation Checklist

- [ ] Add DR-007, DR-008, DR-010, FR-017, FR-018 to module docstring
- [ ] Add `_HNSW_M` and `_HNSW_EF_CONSTRUCTION` constants
- [ ] Add `_SQL_HNSW` SQL template constant (with parameters embedded from constants)
- [ ] Add `_SQL_GIN` SQL template constant
- [ ] Implement `PgVectorStore.create_indexes()` with 3-DDL transactional pattern
