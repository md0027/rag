# Task — task_001_be_parallel_ingestor

## Requirement Reference

- User Story: us_015
- Story Location: .propel/context/tasks/EP-001-II/us_015/us_015.md
- Acceptance Criteria:
  - AC-1: `run_parallel_ingestion(folder_paths)` submits all folders to `ThreadPoolExecutor(max_workers=4)`; returns after all futures resolve
  - AC-2: `get_folder_progress(folder_name) -> dict` returns `{percentage, files_done, files_total, eta_seconds, error_count}` at any time from any thread
  - AC-3: `eta_seconds` = `(files_total - files_done) * avg_seconds_per_file`; `None` until first file completes
  - AC-4: One folder thread exception does not cancel or interrupt sibling threads
  - AC-5: WARNING at 12 GB RSS; `MemoryError` at 15.5 GB RSS (psutil guard per file)
  - AC-6: `error_count` increments once per failed file; remaining files continue
- Edge Cases:
  - Empty list → return `{}`, log INFO, no executor created
  - Zero-files folder → `percentage=100.0`, others zero
  - Duplicate paths → deduplicated before submission
  - More than 4 folders → executor queues extras
  - Progress before start → zero-state default

## Design References

| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |

## Applicable Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |
| Concurrency | concurrent.futures.ThreadPoolExecutor | stdlib |
| Memory | psutil | 5.9.8 |
| File discovery | folder_scanner.scan_folder | internal |

## Task Overview

Create `backend/parallel_ingestor.py` exposing:

1. **`_FolderProgress`** (class) — thread-safe progress state per folder:
   - `__init__(folder_name, files_total)` — initialise counters and `threading.Lock`
   - `record_file_done(duration)` — `files_done += 1`, append duration (for ETA)
   - `record_error()` — `files_done += 1`, `error_count += 1` (no duration)
   - `snapshot() -> dict` — returns thread-safe copy of `{percentage, files_done, files_total, eta_seconds, error_count}`

2. **`_progress_registry: Dict[str, _FolderProgress]`** (module-level dict) + `_registry_lock`

3. **`_folder_name_from_path(folder_path) -> str`** — `os.path.basename` with trailing-sep strip

4. **`_get_or_create_progress(folder_name, files_total) -> _FolderProgress`** — upsert under `_registry_lock`

5. **`_check_memory() -> None`** — `psutil.Process().memory_info().rss`; WARNING at 12 GB, `MemoryError` at 15.5 GB

6. **`_noop_file_ingestor(file_path, folder_name) -> None`** — placeholder stub (replaced by US_016)

7. **`_ingest_folder(folder_path, file_ingestor) -> dict`** — scans folder, creates progress, per-file try/except loop with memory check, returns final snapshot

8. **`run_parallel_ingestion(folder_paths, file_ingestor=_noop_file_ingestor) -> Dict[str, dict]`** — empty guard, dedup, executor submit, collect results with exception isolation

9. **`get_folder_progress(folder_name) -> dict`** — returns snapshot from registry or zero-state default

**Add to `requirements.txt`**: `psutil==5.9.8`

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/parallel_ingestor.py` | CREATE | Parallel orchestration module |
| `backend/requirements.txt` | UPDATE | +1 dependency (`psutil==5.9.8`) |

## Implementation Checklist

- [ ] `_FolderProgress` class with lock, counters, `record_file_done`, `record_error`, `snapshot`
- [ ] Module-level `_progress_registry` dict + `_registry_lock`
- [ ] `_folder_name_from_path` helper
- [ ] `_get_or_create_progress` under registry lock
- [ ] `_check_memory` with psutil soft/hard thresholds
- [ ] `_noop_file_ingestor` stub
- [ ] `_ingest_folder` — scan → progress create → per-file loop with memory check + try/except
- [ ] `run_parallel_ingestion` — empty guard, dedup, ThreadPoolExecutor, result collection
- [ ] `get_folder_progress` — zero-state default when not registered
- [ ] `requirements.txt` updated
