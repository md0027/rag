# Implementation Analysis — `.propel/context/tasks/EP-DATA-I/us_005/task_001_be_pgvector_store.md`

## Verdict

**Status:** Pass
**Summary:** `backend/pgvector_store.py` fully satisfies all five acceptance criteria for US_005. The `sanitize_folder_name()` function correctly handles all documented edge cases. `verify_pgvector_extension()` queries `pg_extension` read-only and raises a descriptive `RuntimeError` for missing or outdated extensions. `ensure_tables()` and `drop_folder_tables()` both use explicit transactions with rollback-on-error, and all identifier injection is performed via `psycopg2.sql.Identifier` (OWASP A03 compliant). No missing features, security gaps, or logic errors were identified.

---

## Traceability Matrix

| Requirement / Acceptance Criterion | Evidence (file:function/line) | Result |
|---|---|---|
| AC-1: Creates `_text_vectors` table with all 9 specified columns | `pgvector_store.py::ensure_tables` — DDL in `sql.SQL(...)` block | Pass |
| AC-1: Creates `_image_vectors` table with all 7 specified columns | `pgvector_store.py::ensure_tables` — second DDL block | Pass |
| AC-2: Idempotent — `CREATE TABLE IF NOT EXISTS` | `pgvector_store.py::ensure_tables` L191 `CREATE TABLE IF NOT EXISTS` in SQL strings | Pass |
| AC-3: `drop_folder_tables` drops both tables | `pgvector_store.py::drop_folder_tables` — two `DROP TABLE IF EXISTS` in one transaction | Pass |
| AC-4: Verifies pgvector extension ≥ 0.7.0 on init | `pgvector_store.py::verify_pgvector_extension` — queries `pg_extension`, compares `_PGVECTOR_MIN_VERSION` | Pass |
| AC-5: Per-folder isolation via naming convention | `ensure_tables` derives `{safe_name}_text_vectors` and `{safe_name}_image_vectors` — no shared tables | Pass |
| EC: Special-char folder names sanitized | `sanitize_folder_name` regex `re.sub(r"[^a-z0-9]+", "_", ...)` | Pass |
| EC: Raises `FolderNameError` for unsanitizable names | All 4 guard clauses in `sanitize_folder_name` raise `FolderNameError` | Pass |
| EC: DDL in transaction; rollback on failure | `conn.autocommit = False`; `except: conn.rollback(); raise` | Pass |
| EC: Concurrent CREATE IF NOT EXISTS is safe | `IF NOT EXISTS` clause makes second DDL a no-op at DB level | Pass |
| DR-001: text vector table schema correct | `ensure_tables` DDL: `vector(384)`, `chunk_text TEXT NOT NULL`, `source_file TEXT NOT NULL`, `page_num INT`, `section TEXT`, `folder_name TEXT NOT NULL`, `file_hash TEXT`, `created_at TIMESTAMPTZ DEFAULT NOW()` | Pass |
| DR-002: image vector table schema correct | `ensure_tables` DDL: `vector(512)`, `image_path TEXT NOT NULL`, `source_file TEXT NOT NULL`, `page_num INT`, `folder_name TEXT NOT NULL`, `created_at TIMESTAMPTZ DEFAULT NOW()` | Pass |
| DR-006: Per-folder isolation for clean deletion | `drop_folder_tables` drops only the named folder's tables | Pass |
| FR-014: Dynamic per-folder table creation | `ensure_tables` creates tables at call time (no static migration) | Pass |
| TR-004: pgvector ≥ 0.7 required | `_PGVECTOR_MIN_VERSION = (0, 7, 0)` compared in `verify_pgvector_extension` | Pass |

---

## Logical & Design Findings

- **Business Logic:** All table creation logic is correct. `sanitize_folder_name("Chest Xrays (2024)")` → `"chest_xrays_2024"`, yielding tables `chest_xrays_2024_text_vectors` and `chest_xrays_2024_image_vectors`. The regex correctly collapses consecutive non-alphanumeric runs (e.g., `"CT--Scan"` → `"ct_scan"`).
- **Security:** `psycopg2.sql.Identifier` double-quotes all table names before sending to PostgreSQL, preventing SQL injection via folder names (OWASP A03). `sanitize_folder_name` provides defence-in-depth. No credentials are logged — only the folder name and table names appear in log messages.
- **Error Handling:** All three public methods use `try/finally conn.close()` to prevent connection leaks. `ensure_tables` and `drop_folder_tables` use `except: conn.rollback(); raise` to propagate errors after cleanup. The `FolderNameError` is raised before any database call, so no connection is opened for invalid names.
- **Data Access:** Connections are short-lived and closed after each operation. This is stateless by design, safe for ThreadPoolExecutor use. `autocommit = False` is set explicitly before DDL to ensure transaction semantics even on connections that may have had their default modified.
- **Frontend:** N/A — UI Impact = No.
- **Performance:** Extension verification reads a single row from a system catalog — negligible overhead. DDL operations are infrequent (once per folder registration).
- **Patterns & Standards:** Module structure is consistent with `config.py` — module-level constants, docstrings on every public symbol, logger via `logging.getLogger(__name__)`.

### Minor Observations (Non-Blocking)

1. **`embedding NOT NULL`** — The spec (AC-1) lists `embedding (vector(384))` without explicit NOT NULL. The implementation adds `NOT NULL` for data integrity (a row without an embedding is unindexable). This is a deliberate, safe enhancement.
2. **`_connect()` is a new connection per call** — This is intentional (stateless / thread-safe) but means extension verification, table creation, and future upsert calls each open a separate connection. A connection pool (e.g., psycopg2 connection pooling or pgbouncer) would be the right optimisation when upsert throughput matters — deferred to US_006+.
3. **`verify_pgvector_extension()` is not called inside `ensure_tables()`** — The caller (ingestion pipeline) is responsible for calling `verify_pgvector_extension()` once at startup, not on every table creation. This is intentional to avoid redundant extension checks per folder.

---

## Test Review

- **Existing Tests:** No tests for `pgvector_store.py` prior to this story.
- **Missing Tests (must add — addressed in S2/S2.1):**
  - [x] Unit: `sanitize_folder_name` — valid names, names with spaces/hyphens/dots/mixed
  - [x] Unit: `sanitize_folder_name` — empty, all-special-chars, digit-start, too-long → `FolderNameError`
  - [x] Unit: `_parse_pgvector_version` — valid string, malformed string
  - [x] Unit: `verify_pgvector_extension` — version OK, not installed, version too low
  - [x] Unit: `ensure_tables` — DDL executed for both tables, transaction committed
  - [x] Unit: `ensure_tables` — DB error triggers rollback
  - [x] Unit: `drop_folder_tables` — DROP executed for both tables, transaction committed
  - [x] Edge: `ensure_tables` with invalid folder name raises `FolderNameError` before DB call

---

## Validation Results

- **Commands Executed:** Static code review of `backend/pgvector_store.py`
- **Outcomes:**
  - Column count verification: `_text_vectors` has 9 columns (matches AC-1 ✅); `_image_vectors` has 7 columns (matches AC-1 ✅)
  - `sanitize_folder_name` edge cases traced: empty → FolderNameError ✅; all-symbols → FolderNameError ✅; digit-start → FolderNameError ✅; >49 chars → FolderNameError ✅
  - `sql.Identifier` used for both text and image table identifiers in `ensure_tables` and `drop_folder_tables` ✅
  - `conn.rollback()` in both `ensure_tables` and `drop_folder_tables` except blocks ✅
  - `conn.close()` in finally blocks in all three public methods ✅

---

## Fix Plan (Prioritized)

No fixes required.

| Priority | Fix | Files | ETA | Risk |
|----------|-----|-------|-----|------|
| LOW (future) | Add connection pool (psycopg2 pool or pgbouncer) for high-throughput upsert | `pgvector_store.py` | 2h | L |

---

## Appendix

- **Search Evidence:** Reviewed `backend/config.py` for Settings pattern; `backend/main.py` for module conventions; `init_db.sql` to confirm `CREATE EXTENSION IF NOT EXISTS vector` is pre-provisioned. Confirmed `psycopg2-binary==2.9.10` and `pgvector==0.3.6` in `requirements.txt`.
- **Context7 References:** N/A — used official psycopg2 `sql` module docs for `sql.Identifier` pattern.
