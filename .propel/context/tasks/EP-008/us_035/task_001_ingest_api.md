# Task 001 — Add FolderProgressResponse and IngestJobResponse schemas

**Story**: US_035
**File**: `backend/schemas.py`

- Add `ErrorEntry(BaseModel)` — `{file: str, message: str}`
- Add `FolderProgressResponse(BaseModel)` — AC-3/AC-4 response item
- Add `IngestJobResponse(BaseModel)` — AC-2 response for POST /ingest/folder

---

# Task 002 — Add get_ingestion_summary to StateTracker

**Story**: US_035
**File**: `backend/state_tracker.py`

Add `get_ingestion_summary(folder_name) -> dict`:
- Queries `ingestion_state` GROUP BY status for counts
- Returns `{files_done, files_total, error_count, errors (last 10)}`

---

# Task 003 — Implement routers/ingest.py

**Story**: US_035
**File**: `backend/routers/ingest.py`

### Endpoints
- `POST /ingest/folder` (AC-1, AC-2, AC-6) — 202 with job_id
- `GET /ingest/status` (AC-3, AC-4, AC-5) — list[FolderProgressResponse]

### Background task
`_run_ingestion(folder_path, folder_name, job_id)`:
- Updates folder status → "indexing"
- Scans with `folder_scanner.scan_folder()`
- Processes each file with `make_file_ingestor(tracker)` (no-op stubs for sprint)
- Updates folder status → "indexed" | "error"
- Removes from `_active_jobs`

### AC-6 path guard
```python
abs_path = os.path.abspath(folder_path)
allowed_base = os.path.abspath(get_settings().allowed_base_path)
if not (abs_path == allowed_base or abs_path.startswith(allowed_base + os.sep)):
    raise HTTPException(400, "Folder path is outside the allowed base directory")
```
