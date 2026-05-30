# Task - TASK_002

## Requirement Reference
- User Story: us_037
- Story Location: .propel/context/tasks/EP-009/us_037/us_037.md
- Acceptance Criteria:
    - AC-6: Startup event in `main.py` asserts `data/extracted_images/` exists (creating if absent) AND that `DATABASE_URL` does not contain any of `amazonaws.com`, `azure.com`, `supabase.io`, `neon.tech`; if it does, aborts with `RuntimeError("DATABASE_URL points to a remote host — violates NFR-010 local data requirement")`; error written to stderr only, never forwarded to any HTTP response
- Edge Case:
    - `data/` directory missing on fresh deploy — `os.makedirs("data/extracted_images", exist_ok=True)` handles silently ✅ (already in code)
    - Test environments with `:memory:` SQLite are not affected by this check (DATABASE_URL check is on the Postgres URL, not sqlite_path)

## Design References (Frontend Tasks Only)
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

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python / FastAPI | 3.11 / 0.115.0 |
| Settings | pydantic-settings | 2.5.2 |

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | No |
| **AIR Requirements** | N/A |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | N/A |

## Mobile References (Mobile Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **Mobile Impact** | No |
| **Platform Target** | N/A |
| **Min OS Version** | N/A |
| **Mobile Framework** | N/A |

## Task Overview
Extend the existing `startup_event` function in `main.py` to assert data locality: after loading settings, check that `DATABASE_URL` does not point to a cloud-hosted Postgres service. If a cloud hostname is detected, raise `RuntimeError` with the exact message `"DATABASE_URL points to a remote host — violates NFR-010 local data requirement"`. Log the error to stderr via `logger.critical()` before raising so operators have a clear audit trail (OWASP A09). The error must never reach an HTTP response body to prevent information disclosure.

The `os.makedirs("data/extracted_images", exist_ok=True)` call is already present in `startup_event` and satisfies the directory creation portion of AC-6.

## Dependent Tasks
- TASK_001 — `_REMOTE_DB_HOSTS` constant is defined in `config.py`; import the same tuple from `config` to avoid duplication

## Impacted Components
- `backend/main.py` — `startup_event` async function

## Implementation Plan
1. Import `_REMOTE_DB_HOSTS` from `config` at the top of `main.py`.
2. In `startup_event`, after `settings = get_settings()`, iterate `_REMOTE_DB_HOSTS`:
   - If `host in settings.database_url.lower()` → `logger.critical(...)` + `raise RuntimeError("DATABASE_URL points to a remote host — violates NFR-010 local data requirement")`
3. The existing `os.makedirs("data/extracted_images", exist_ok=True)` line remains unchanged.

## Current Project State
```
backend/
  main.py       ← modify startup_event
  config.py     ← _REMOTE_DB_HOSTS exported (from TASK_001)
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | backend/main.py | Import `_REMOTE_DB_HOSTS`; add cloud-host check inside `startup_event` |

## External References
- [OWASP A09 — Security Logging and Monitoring Failures](https://owasp.org/Top10/A09_2021-Security_Logging_and_Monitoring_Failures/)

## Build Commands
- `cd backend && python -m pytest tests/test_main_health.py -v`

## Implementation Validation Strategy
- [ ] Unit tests pass
- [ ] Startup with `DATABASE_URL=postgresql://postgres:pass@mydb.amazonaws.com:5432/db` raises `RuntimeError` and logs to stderr
- [ ] Startup with `DATABASE_URL=postgresql://postgres:pass@postgres:5432/radiology_rag` proceeds normally

## Implementation Checklist
- [ ] Import `_REMOTE_DB_HOSTS` in `main.py`
- [ ] After `settings = get_settings()` in `startup_event`, add the cloud-host loop
- [ ] Confirm `RuntimeError` message matches spec exactly
- [ ] Confirm error is logged via `logger.critical()` before raising (never in HTTP response)
