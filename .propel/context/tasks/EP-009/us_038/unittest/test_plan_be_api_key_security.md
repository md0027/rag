# Test Plan - test_plan_be_api_key_security

## Requirement Reference
- **User Story**: us_038
- **Story Location**: .propel/context/tasks/EP-009/us_038/us_038.md
- **Layer**: BE
- **Related Test Plans**: N/A
- **Acceptance Criteria Covered**:
  - AC-1: API Key Loaded via python-dotenv Only — loaded exclusively via `os.environ.get` after `load_dotenv()`
  - AC-3: API Key Never Appears in Log Files — `_scrub_sensitive()` function; assertion `"sk-ant-" not in log_content`
  - AC-4: API Key Never Included in HTTP Responses — response models have no key fields; `/health` returns only `{"status": "ok", "version": "1.0.0"}`
  - AC-5: Missing API Key Produces Clear Startup Error — `ValueError("ANTHROPIC_API_KEY is required but not set...")` raised and printed to stderr

## Test Plan Overview

Unit tests for the API key security features added in US_038:
1. `_scrub_sensitive()` function in `audit_logger.py` — verifies key patterns are scrubbed from any string
2. `write_audit_entry()` scrubbing behaviour — verifies no `sk-ant-*` appears in written log lines
3. `startup_event()` in `main.py` — verifies explicit `ValueError` with correct message when `ANTHROPIC_API_KEY` is absent
4. Static assertions — verifies `/health` response contains no key fields

## Dependent Tasks
- task_001_audit_log_api_key_scrubber.md (must be implemented first)
- task_002_startup_api_key_validation.md (must be implemented first)

## Components Under Test

| Component | Type | File Path | Responsibilities |
|-----------|------|-----------|------------------|
| `_scrub_sensitive` | function | backend/audit_logger.py | Replaces `sk-ant-*` with `[REDACTED]` |
| `write_audit_entry` | function | backend/audit_logger.py | Belt-and-suspenders: scrubs line before disk write |
| `startup_event` | coroutine | backend/main.py | Raises `ValueError` with exact AC-5 message when key absent |
| `health` | route handler | backend/main.py | Returns only `{"status","version"}` — no key fields |

## Test Cases

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-001 | positive | `_scrub_sensitive` replaces full key | Text containing `sk-ant-api03-ABC123abc-xyz` | `_scrub_sensitive(text)` called | Returns string with `[REDACTED]` | `"sk-ant-" not in result`, `"[REDACTED]" in result` |
| TC-002 | positive | `_scrub_sensitive` handles multiple occurrences | Text with two key occurrences | `_scrub_sensitive(text)` called | Both replaced | Count of `[REDACTED]` == 2 |
| TC-003 | positive | `_scrub_sensitive` is a no-op on safe strings | Text with no `sk-ant-` pattern | `_scrub_sensitive(text)` called | String returned unchanged | `result == original` |
| TC-004 | positive | `write_audit_entry` log line contains no key | `session_id` accidentally contains `sk-ant-*` fragment | `write_audit_entry(session_id="sk-ant-test-session", ...)` | Line written to log | `"sk-ant-" not in log_content` |
| TC-005 | positive | Startup passes with valid API key | `ANTHROPIC_API_KEY` set to `sk-ant-test` | `startup_event()` awaited | Completes without exception | No exception raised |
| TC-006 | negative | Startup raises ValueError when key missing | `ANTHROPIC_API_KEY` not in `os.environ` | `startup_event()` awaited | `ValueError` raised | `str(exc) == "ANTHROPIC_API_KEY is required but not set. Add it to your .env file."` |
| TC-007 | negative | Startup raises ValueError when key is empty string | `ANTHROPIC_API_KEY=""` | `startup_event()` awaited | `ValueError` raised | Same message |
| TC-008 | positive | Error message printed to stderr | `ANTHROPIC_API_KEY` not set | `startup_event()` awaited | Message printed to `sys.stderr` | Captured stderr contains the message |
| TC-009 | positive | `/health` response has no API key fields | Valid app running | `GET /health` | 200 with `{"status","version"}` only | No `api_key`, `anthropic_key` fields in body |
| EC-001 | edge_case | `_scrub_sensitive` on partial key prefix only | Text with `sk-ant-` but no suffix chars | Pattern does not match (requires at least one char after prefix) | String returned unchanged | `result == original` (no match for zero-width suffix) |

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | backend/tests/test_api_key_security.py | New test file covering US_038 AC-1/3/4/5 |

## Mocking Strategy

| Dependency | Mock Type | Mock Behavior | Return Value |
|------------|-----------|---------------|--------------|
| `audit_logger._LOG_PATH` | `patch.object` | Redirect to `tmp_path / "audit.log"` | N/A |
| `os.environ` | `monkeypatch.setenv/delenv` | Control presence of `ANTHROPIC_API_KEY` | N/A |
| `sys.stderr` | `io.StringIO` + `contextlib.redirect_stderr` | Capture stderr output | String buffer |
| `get_settings` | `patch` | Return minimal settings mock | Settings-like object |

## Test Data

| Scenario | Input Data | Expected Output |
|----------|------------|-----------------|
| Full key | `"Bearer sk-ant-api03-ABC123abc-xyz_000"` | `"Bearer [REDACTED]"` |
| Multiple keys | `"key1=sk-ant-aaa key2=sk-ant-bbb"` | `"key1=[REDACTED] key2=[REDACTED]"` |
| Safe text | `"session-123"` | `"session-123"` |
| Empty string | `""` | `""` |
| Key in JSON line | `'{"session_id":"sk-ant-leaked"}'` | `'{"session_id":"[REDACTED]"}'` |

## Test Commands
- **Run Tests**: `cd backend && python -m pytest tests/test_api_key_security.py -v`
- **Run with Coverage**: `cd backend && python -m pytest tests/test_api_key_security.py --cov=audit_logger --cov=main --cov-report=term-missing`
- **Run Single Test**: `cd backend && python -m pytest tests/test_api_key_security.py::test_scrub_replaces_key -v`

## Coverage Target
- **Line Coverage**: 100%
- **Branch Coverage**: 100%
- **Critical Paths**: `_scrub_sensitive()` (all branches), `startup_event()` key-absent branch

## Documentation References
- **Framework Docs**: https://docs.pytest.org/
- **Project Test Patterns**: backend/tests/test_audit_logger.py

## Implementation Checklist
- [ ] Create `backend/tests/test_api_key_security.py`
- [ ] Implement TC-001 through TC-009
- [ ] Implement EC-001
- [ ] Run test suite and confirm all pass
- [ ] Confirm no `sk-ant-*` appears in any captured log output
