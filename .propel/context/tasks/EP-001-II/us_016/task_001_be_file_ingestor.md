# Task: task_001_be_file_ingestor

## Summary

Implement the resume-safe per-file ingestion state machine and error isolation layer (US_016).

Two deliverables:

1. **State-tracker extensions** (`backend/state_tracker.py`):
   - Add `error_message TEXT` column to `ingestion_state` table (schema + idempotent migration).
   - Update `set_file_error` to persist the error message.
   - Add `reset_in_progress_to_pending(folder_name) -> int` for AC-4 startup recovery.
   - Add `update_total_chunks(folder_name, file_path, total_chunks)` for mid-pipeline state update.
   - Add `update_chunks_done(folder_name, file_path, chunks_done)` for AC-6 per-chunk tracking.

2. **New module** `backend/file_ingestor.py`:
   - `compute_file_hash(file_path) -> str` — SHA-256 hex digest (64 KB blocks).
   - `should_skip_file(file_path, folder_name, current_hash, tracker) -> bool` — AC-3 resume check.
   - `_noop_parse_and_chunk`, `_noop_embed`, `_noop_store` — test / placeholder stubs.
   - `make_file_ingestor(tracker, parse_and_chunk_fn, embed_fn, store_fn) -> Callable[[str, str], None]`
     Returns a thread-safe per-file callable that matches the
     `file_ingestor(file_path, folder_name)` signature required by
     `parallel_ingestor.run_parallel_ingestion`.

## State Machine (AC-2)

```
pending → in_progress → done
                      ↘ error
```

`in_progress` rows left over from a previous interrupted run are reset to
`pending` once per folder per ingestion run (AC-4), via `reset_in_progress_to_pending`.

## AC Traceability

| AC   | Implementation point |
|------|----------------------|
| AC-1 | `upsert_file_state` + new columns in schema |
| AC-2 | `set_file_in_progress` / `set_file_done` / `set_file_error` calls in `ingest_file` |
| AC-3 | `should_skip_file` + early return in `ingest_file` |
| AC-4 | `reset_in_progress_to_pending` called in closure's per-folder init block |
| AC-5 | `except Exception` → `set_file_error(…, error_message=str(exc))` + re-raise |
| AC-6 | `update_total_chunks` after parse; `update_chunks_done` per stored chunk |

## Files Changed

- `backend/state_tracker.py` — extended (schema migration + 4 new/updated methods)
- `backend/file_ingestor.py` — new module

## No New Dependencies

All required packages (`hashlib`, `threading`, `os`, `logging`) are Python stdlib or
already present in `requirements.txt`.
