# Unit Test Plan - task_001_be_audit_logging

## Requirement Reference
- **User Story**: US_024
- **Story Location**: .propel/context/tasks/EP-004/us_024/us_024.md
- **Layer**: BE
- **Acceptance Criteria Covered**:
  - AC-1: `_assert_caching_enabled` raises `ConfigurationError` if `cache_control` missing
  - AC-2: JSON-lines entry written with exactly 8 allowed fields; no raw text
  - AC-3: `logs/` directory auto-created; append mode
  - AC-4: WARNING emitted when generation latency > 5000ms
  - AC-5: WARNING emitted when first-token latency > 3000ms
  - AC-6: No raw prompt/chunk/image data in audit entry

## Test Plan Overview

Two test files:

1. **`backend/tests/test_audit_logger.py`** — unit tests for `audit_logger.py`: directory creation, schema correctness, sensitive-data exclusion, disk-error handling, thread-safety smoke test
2. **`backend/tests/test_audit_integration.py`** — integration tests for `ClaudeProvider`: `_assert_caching_enabled`, latency warnings patched with `time.monotonic`, audit write calls verified via mock

## Components Under Test

| Component | Type | File Path | Responsibilities |
|-----------|------|-----------|------------------|
| `write_audit_entry` | function | `backend/audit_logger.py` | JSON-lines write, schema enforcement |
| `_init_log_dir` | function | `backend/audit_logger.py` | Directory creation |
| `ClaudeProvider._assert_caching_enabled` | static method | `backend/claude_provider.py` | Cache-control assertion |
| `ClaudeProvider.generate()` | method | `backend/claude_provider.py` | Latency timing + audit call |
| `ClaudeProvider.stream()` | async generator | `backend/claude_provider.py` | First-token + full latency + audit call |

## Test Cases — audit_logger.py

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-001 | positive | Valid entry written as valid JSON line | Patched `_LOG_PATH` (tmp file) | `write_audit_entry(...)` | File contains valid JSON | `json.loads(line)` succeeds; all 8 fields present |
| TC-002 | positive | Entry contains exactly the AC-2 fields | Patched path | `write_audit_entry(...)` | No extra fields | `set(entry.keys()) == _ALLOWED_FIELDS` |
| TC-003 | positive | Entries are appended, not overwritten | Patched path with existing content | Two `write_audit_entry()` calls | Both entries in file | File has 2 lines; first line preserved |
| TC-004 | negative | OSError is caught; CRITICAL log emitted; no exception propagated | Patched `_LOG_PATH.open` raises `OSError` | `write_audit_entry(...)` | No exception raised | `logger.critical` called once |
| TC-005 | positive | `logs/` directory created if absent | Patched `_LOG_DIR.mkdir` | `_init_log_dir()` called | mkdir called with `parents=True, exist_ok=True` | mkdir mock called with correct kwargs |
| EC-001 | edge_case | Concurrent writes produce no partial lines | Real temp file | 10 threads each call `write_audit_entry` | All 10 lines written completely | Each line parses as valid JSON |

## Test Cases — _assert_caching_enabled

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-006 | positive | Valid block with `cache_control` passes | Block with `{"cache_control": {"type": "ephemeral"}}` | `_assert_caching_enabled([block])` | No exception | — |
| TC-007 | negative | Block missing `cache_control` raises ConfigurationError | Block without `cache_control` key | `_assert_caching_enabled([block])` | `ConfigurationError` raised | message == "Prompt caching not configured: system prompt block missing cache_control" |
| TC-008 | negative | Block with wrong `cache_control` value raises | Block with `{"cache_control": {"type": "persistent"}}` | `_assert_caching_enabled([block])` | `ConfigurationError` raised | exception raised |
| TC-009 | positive | Empty block list passes (no blocks to check) | `[]` | `_assert_caching_enabled([])` | No exception | — |

## Test Cases — generate() latency + audit integration

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-010 | positive | `write_audit_entry` called with status="success" on success | Mocked SDK, mocked breaker, patched `write_audit_entry` | `generate()` completes | `write_audit_entry` called once | call kwargs contain `status="success"` |
| TC-011 | negative | `write_audit_entry` called with status="error" when SDK raises | SDK raises `APIStatusError`; patched `write_audit_entry` | `generate()` raises | `write_audit_entry` called with `status="error"` | `write_audit_entry` call count == 1; status == "error" |
| TC-012 | positive | WARNING logged when latency > 5000ms | `time.monotonic` returns 0 then 6.0 (6000ms) | `generate()` completes | WARNING emitted | `logger.warning` called; message contains "5000ms" |
| TC-013 | positive | No WARNING when latency ≤ 5000ms | `time.monotonic` returns 0 then 2.0 (2000ms) | `generate()` completes | No WARNING | `logger.warning` not called |

## Test Cases — stream() latency + audit integration

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-014 | positive | `write_audit_entry` called with status="success" after clean stream | Mocked stream ctx; patched `write_audit_entry` | `stream()` iterated fully | `write_audit_entry` called once | status == "success" |
| TC-015 | negative | `write_audit_entry` called with status="error" on APIStatusError | Stream raises `APIStatusError` | `stream()` iterated | `write_audit_entry` called with `status="error"` | call count == 1 |
| TC-016 | positive | First-token WARNING when > 3000ms | `time.monotonic` sequence: 0, 4.0 (on first token), 5.0 (end) | `stream()` iterated | WARNING containing "NFR-001" | `logger.warning` called with "NFR-001" substring |
| TC-017 | positive | Generation WARNING when full latency > 5000ms | `time.monotonic` returns 0 then 6.0 at end | `stream()` iterated | WARNING containing "p95" | `logger.warning` called with "p95" substring |

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/tests/test_audit_logger.py` | Unit tests for `audit_logger.py` (TC-001 to TC-005, EC-001) |
| CREATE | `backend/tests/test_audit_integration.py` | ClaudeProvider audit integration tests (TC-006 to TC-017) |

## Mocking Strategy

| Dependency | Mock Type | Mock Behavior | Return Value |
|------------|-----------|---------------|--------------|
| `audit_logger._LOG_PATH` | patch | Temp file via `tmp_path` fixture | `pathlib.Path(tmp_path / "audit.log")` |
| `audit_logger._LOG_DIR` | patch | Temp directory | `tmp_path` |
| `claude_provider.write_audit_entry` | patch | Capture calls | MagicMock() |
| `claude_provider.time` | patch | Controlled `monotonic()` | Configured return sequence |
| `claude_provider.get_circuit_breaker` | patch | CLOSED mock | `MagicMock(check_or_raise=lambda: None)` |
| `claude_provider.get_settings` | patch | SimpleNamespace | `max_output_tokens=8192, ...` |
| `claude_provider.anthropic.Anthropic` | patch | Mock SDK client | MagicMock with `messages.create` |
| `claude_provider.anthropic.AsyncAnthropic` | patch | Mock async SDK | AsyncMock with `messages.stream` |
