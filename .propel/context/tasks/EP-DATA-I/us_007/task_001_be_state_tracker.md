# Task — task_001_be_state_tracker

## Requirement Reference

- User Story: us_007
- Story Location: .propel/context/tasks/EP-DATA-I/us_007/us_007.md
- Acceptance Criteria:
  - AC-1: `init_schema()` creates `ingestion_state` table with all DR-003 columns: folder_name, file_path, file_hash, status (pending/in_progress/done/error), chunks_done, total_chunks, started_at, completed_at
  - AC-2: `init_schema()` creates `registered_folders` table with all DR-004 columns: name (PK), path (UNIQUE), size_bytes, file_count, index_status (pending/indexing/indexed/error), created_at
  - AC-3: `register_folder(name, path)` inserts record with computed size_bytes, file_count, index_status="pending", created_at=UTC now; raises `FolderAlreadyRegisteredError` on duplicate name
  - AC-4: `set_file_in_progress(folder_name, file_path)` transitions status to "in_progress" and sets started_at=UTC now, persisted immediately
  - AC-5: `get_done_files(folder_name)` returns records where status="done" enabling caller to skip already-ingested files
  - AC-6: `get_folders()` returns all `registered_folders` records with current index_status
- Edge Cases:
  - DB file auto-created on first access via `sqlite3.connect` (no pre-existing file needed)
  - Duplicate folder name → PRIMARY KEY violation → `FolderAlreadyRegisteredError` raised
  - Corrupted DB → `sqlite3.DatabaseError` propagates with clear message
  - Concurrent threads → WAL mode enabled per connection via `PRAGMA journal_mode=WAL`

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
| Database | SQLite | 3.x (stdlib) |
| Library | sqlite3 | stdlib |

## Task Overview

Create `backend/state_tracker.py` — a SQLite-backed state tracking module for the Radiology RAG ingestion pipeline. Implements per-file progress tracking (`ingestion_state`) and folder lifecycle management (`registered_folders`) using Python stdlib `sqlite3` with WAL mode for concurrent-read safety. No external dependencies are required.

## Dependent Tasks

None within this story. Requires US_001 for project scaffolding (Python env, data/ directory convention).

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/state_tracker.py` | CREATE | New module |

## Implementation Plan

1. **`FolderAlreadyRegisteredError(ValueError)`** — custom exception for duplicate folder registration
2. **`_compute_folder_stats(folder_path)`** — private helper using `os.walk` to compute (size_bytes, file_count); silently skips unreadable files
3. **`StateTracker.__init__(db_path=None)`** — stores DSN; calls `init_schema()` for auto-create on first access
4. **`StateTracker._get_db_path()`** — returns `self._db_path` or deferred `get_settings().sqlite_path`
5. **`StateTracker._connect()`** — `sqlite3.connect(path, check_same_thread=False)`, `row_factory=sqlite3.Row`, `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`; `os.makedirs` for parent directory
6. **`StateTracker.init_schema()`** — `CREATE TABLE IF NOT EXISTS` both tables; `UNIQUE(folder_name, file_path)` on `ingestion_state` enables upsert ON CONFLICT
7. **`StateTracker.register_folder(name, path)`** — compute stats, INSERT; catch `sqlite3.IntegrityError` → raise `FolderAlreadyRegisteredError`
8. **`StateTracker.upsert_file_state(folder_name, file_path, file_hash, total_chunks=0)`** — `INSERT ... ON CONFLICT DO UPDATE SET ... WHERE file_hash != excluded.file_hash` (only resets if hash changed)
9. **`StateTracker.set_file_in_progress(folder_name, file_path)`** — `UPDATE ... SET status='in_progress', started_at=UTC_now`
10. **`StateTracker.set_file_done(folder_name, file_path, chunks_done)`** — `UPDATE ... SET status='done', chunks_done=?, completed_at=UTC_now`
11. **`StateTracker.set_file_error(folder_name, file_path)`** — `UPDATE ... SET status='error'`
12. **`StateTracker.get_done_files(folder_name)`** — `SELECT ... WHERE folder_name=? AND status='done'`; returns `list[dict]`
13. **`StateTracker.get_folders()`** — `SELECT * FROM registered_folders`; returns `list[dict]`
14. **`StateTracker.update_folder_status(name, status)`** — validates against `_FOLDER_STATUSES`; `UPDATE registered_folders SET index_status=?`

## Current Project State

```
backend/
├── config.py              (sqlite_path setting already present)
├── pgvector_store.py
├── main.py
├── requirements.txt       (no new deps — sqlite3 is stdlib)
└── tests/
    └── test_state_tracker.py  ← CREATE (US_007 tests)
```

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/state_tracker.py` | Full state tracker module |

## Implementation Validation Strategy

- [ ] Unit tests pass using real SQLite in `tmp_path` (no mocking needed)
- [ ] Tables created with correct column names and constraints
- [ ] `register_folder` computes non-zero stats for directories containing files
- [ ] `upsert_file_state` only resets status when hash differs
- [ ] All status-transition methods produce correct DB state

## Implementation Checklist

- [ ] Define `FolderAlreadyRegisteredError`
- [ ] Implement `_compute_folder_stats()` private helper
- [ ] Implement `StateTracker.__init__` with auto-schema-init
- [ ] Implement `StateTracker._connect()` with WAL + row_factory
- [ ] Implement `StateTracker.init_schema()` — both tables, idempotent
- [ ] Implement `StateTracker.register_folder()` with stats + error handling
- [ ] Implement `StateTracker.upsert_file_state()` with hash-aware ON CONFLICT upsert
- [ ] Implement status-transition methods (in_progress, done, error)
- [ ] Implement query methods (get_done_files, get_folders)
- [ ] Implement `StateTracker.update_folder_status()` with validation
