# Implementation Analysis — task_001_be_file_ingestor (US_016)

## Completeness vs Acceptance Criteria

| AC   | Status | Notes |
|------|--------|-------|
| AC-1 | ✅ | `error_message TEXT` added to `ingestion_state` schema; all required fields populated via `upsert_file_state` + `set_file_in_progress` + `set_file_done`. |
| AC-2 | ✅ | Strict `pending → in_progress → done` / `in_progress → error` transitions enforced in `ingest_file`; no other paths exist. |
| AC-3 | ✅ | `should_skip_file` queries `get_done_files` and compares `file_hash`; matching hash → early return with no re-embedding. |
| AC-4 | ✅ | `reset_in_progress_to_pending(folder_name)` called inside `init_lock` guard on first call per folder per closure instance. |
| AC-5 | ✅ | `except Exception` catches pipeline failures, calls `set_file_error(…, error_message=str(exc)[:1024])`, then re-raises for `parallel_ingestor` `error_count`. |
| AC-6 | ✅ | `update_total_chunks` called after parse; `update_chunks_done(chunk_index + 1)` called after each successful `store_fn` call. |

## Edge Cases

| Edge case | Handling |
|-----------|----------|
| File deleted between runs | `os.path.exists` guard → `upsert + in_progress + set_file_error("file_not_found")` → `FileNotFoundError` re-raised. |
| Zero-chunk file | `total_chunks == 0` branch → `set_file_done(chunks_done=0)` immediately; skip embed/store. |
| `in_progress` row at startup | `reset_in_progress_to_pending` in per-folder init block. |
| Disk full during state write | Inner `except Exception as db_exc` swallows DB write failure, logs WARNING, then the outer pipeline exception is re-raised. |
| `error` row from previous run | `upsert_file_state`'s `ON CONFLICT … WHERE file_hash != excluded.file_hash` does NOT reset rows with same hash; an error row with same hash stays. But `should_skip_file` only skips `done` rows — so an `error` row will be re-processed. |
| Concurrent threads same folder | `threading.Lock()` around `initialized_folders` set operations — safe. |

## Design Decisions

- **Re-raise after error recording**: `ingest_file` re-raises after calling `set_file_error` so `parallel_ingestor._ingest_folder`'s `except Exception` block increments `error_count` (US_015 AC-6). This is the only way to keep error_count accurate without coupling `file_ingestor` to `parallel_ingestor` internals.
- **Injectable pipeline steps**: `parse_and_chunk_fn`, `embed_fn`, `store_fn` are passed to `make_file_ingestor` so the state machine can be tested in isolation without real ML models or a live database.
- **`compute_file_hash` local to module**: avoids importing `pgvector_store` (psycopg2 dependency) in test environments.
- **`error_message[:1024]` truncation**: prevents excessively long exception tracebacks filling the SQLite column.
- **`_noop_*` stubs** are exported so callers can build partial factories by overriding only what they need.

## No Security Issues

- No SQL injection: all `state_tracker` methods use parameterised queries (`?` placeholders).
- No path traversal: `file_path` is consumed as-is for `os.path.exists` / `open`; sanitisation is the caller's (router layer) responsibility.

## No New Dependencies

- `hashlib`, `threading`, `os`, `logging`, `typing` are all Python stdlib.
