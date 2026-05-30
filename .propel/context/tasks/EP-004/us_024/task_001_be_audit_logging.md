# Task - task_001_be_audit_logging

## Requirement Reference
- User Story: US_024
- Story Location: .propel/context/tasks/EP-004/us_024/us_024.md
- Acceptance Criteria:
    - AC-1: `ClaudeProvider._assert_caching_enabled(system_blocks)` raises `ConfigurationError` if `cache_control` is missing from any block
    - AC-2: JSON-lines entry appended to `logs/audit.log` per call — timestamp, session_id, model, prompt_tokens, completion_tokens, total_tokens, latency_ms, status; NO raw text/image data
    - AC-3: `logs/` directory created at startup if absent; append mode; restarts never truncate
    - AC-4: WARNING logged when generation latency > 5000ms
    - AC-5: WARNING logged when first-token latency (e2e) > 3000ms
    - AC-6: Audit entry must NOT contain raw prompt text, chunk text, or base64 image data
- Edge Cases:
    - Cache_control removed at runtime fires assertion at call time (not startup)
    - Disk-full `OSError` on audit write: CRITICAL log emitted; API call proceeds
    - Token counts from streaming: written after stream completion from final usage object
    - Concurrent log writes protected by `threading.Lock`
    - Latency via `time.monotonic()`; timestamp via `datetime.utcnow().isoformat()`
    - Circuit breaker intercept: no audit log written (no API invocation)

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
| AI/ML | Anthropic Python SDK | 0.40.0 |
| Logging | Python stdlib `logging` + JSON-lines | N/A |

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | Yes |
| **AIR Requirements** | AIR-O03 (audit logging), AIR-S03 (no sensitive data in logs), AIR-Q02 (latency monitoring) |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | Anthropic |

## Task Overview

Create `backend/audit_logger.py` implementing a thread-safe JSON-lines audit logger with `logs/` directory auto-creation, disk-error resilience, and a global `write_audit_entry()` function. Add `_assert_caching_enabled()` static method to `ClaudeProvider`. Integrate latency measurement and audit logging into `generate()` and `stream()`.

## Dependent Tasks

task_001_be_circuit_breaker (US_023) — `generate()` and `stream()` must already use circuit breaker (done).

## Impacted Components

- **NEW** `backend/audit_logger.py` — JSON-lines audit log writer
- **MODIFY** `backend/claude_provider.py` — add `_assert_caching_enabled()`, latency tracking, audit log calls

## Implementation Plan

1. **Create `backend/audit_logger.py`**:
   - On import, call `_init_log_dir()` which creates `logs/` via `Path("logs").mkdir(parents=True, exist_ok=True)`
   - Module-level `_log_lock = threading.Lock()`
   - `_LOG_PATH = Path("logs") / "audit.log"`
   - `write_audit_entry(session_id, model, prompt_tokens, completion_tokens, total_tokens, latency_ms, status)` — builds a `dict` with exactly the AC-2 fields; serialises with `json.dumps`; acquires lock; opens `_LOG_PATH` in append mode; writes one line; on `OSError` catches and emits `logger.critical()`

2. **Add `_assert_caching_enabled()` to `ClaudeProvider`** (AC-1):
   - `@staticmethod` method accepting `system_blocks: list[dict]`
   - For each block: check `block.get("cache_control") == {"type": "ephemeral"}`; if not, raise `ConfigurationError("Prompt caching not configured: system prompt block missing cache_control")`
   - Call in `generate()` and `stream()` immediately after building `system_block`

3. **Integrate latency + audit in `generate()`** (AC-2, AC-4):
   - Record `t0 = time.monotonic()` before the `get_circuit_breaker().call(...)` line
   - After response: `latency_ms = int((time.monotonic() - t0) * 1000)`
   - Emit `WARNING` if `latency_ms > 5000`
   - Call `write_audit_entry(session_id or "", model, prompt_tokens, completion_tokens, total_tokens, latency_ms, "success")` — token counts from `response.usage`
   - On exception (re-raised): write `status="error"` entry with 0 token counts

4. **Integrate latency + audit in `stream()`** (AC-2, AC-4, AC-5):
   - Record `t0 = time.monotonic()` before `async with messages.stream(...)`
   - Capture `first_token_logged = False`; on first `text` token: compute `first_token_ms = int((time.monotonic() - t0) * 1000)`; emit WARNING if > 3000ms
   - After `stream_ctx` completes: `latency_ms = int((time.monotonic() - t0) * 1000)`; emit WARNING if > 5000ms
   - Get token counts from `stream_ctx.get_final_message().usage` after stream; call `write_audit_entry(...)` with status="success"
   - On exception: `latency_ms = int((time.monotonic() - t0) * 1000)`; call `write_audit_entry(...)` with status="error" and zero token counts

## Current Project State

```
backend/
  audit_logger.py      ← NEW
  circuit_breaker.py
  claude_provider.py   ← MODIFY
  config.py
  session_memory.py
  main.py
  routers/
    chat.py
logs/                  ← created at runtime
  audit.log
```

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/audit_logger.py` | Thread-safe JSON-lines audit logger |
| MODIFY | `backend/claude_provider.py` | `_assert_caching_enabled`, latency timing, audit log calls |

## External References

- [Python logging — best practices](https://docs.python.org/3/howto/logging.html)
- [Anthropic SDK — Message usage object](https://docs.anthropic.com/en/api/messages)

## Build Commands

```bash
cd backend && pytest tests/ -v
```

## Implementation Validation Strategy

- [ ] `logs/audit.log` created on first run; no truncation on restart
- [ ] Each audit entry is valid JSON with exactly the AC-2 fields
- [ ] No `chunk_text` or `base64` substring in any written entry
- [ ] Latency WARNING emitted when > 5000ms (generate) or > 3000ms (first token, stream)
- [ ] [AI Tasks] Audit logging verified (no PII in logs)
- [ ] [AI Tasks] `_assert_caching_enabled` rejects blocks without `cache_control`

## Implementation Checklist

- [ ] Create `backend/audit_logger.py` with `_init_log_dir()`, `_log_lock`, `write_audit_entry()`
- [ ] Handle `OSError` in `write_audit_entry()` — CRITICAL log, do not raise
- [ ] Add `_assert_caching_enabled(system_blocks)` static method to `ClaudeProvider`
- [ ] Call `_assert_caching_enabled` in `generate()` after building `system_block`
- [ ] Measure latency in `generate()` and write audit entry (success + error paths)
- [ ] Emit WARNING in `generate()` if `latency_ms > 5000`
- [ ] Call `_assert_caching_enabled` in `stream()` after building `system_block`
- [ ] Measure first-token latency in `stream()`; emit WARNING if > 3000ms
- [ ] Measure full latency in `stream()`; emit WARNING if > 5000ms; write audit entry
