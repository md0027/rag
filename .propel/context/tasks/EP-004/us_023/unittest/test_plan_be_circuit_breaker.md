# Unit Test Plan - task_001_be_circuit_breaker

## Requirement Reference
- **User Story**: US_023
- **Story Location**: .propel/context/tasks/EP-004/us_023/us_023.md
- **Layer**: BE
- **Related Test Plans**: N/A (backend-only story)
- **Acceptance Criteria Covered**:
  - AC-1: CLOSED state — fn invoked normally; counter resets on success
  - AC-2: 3 consecutive failures → OPEN; subsequent calls raise HTTPException(503)
  - AC-3: 30 s cooldown → HALF-OPEN; trial probe; CLOSED on success, OPEN on failure
  - AC-4: `max_tokens` = `min(config.max_output_tokens, 8192)` in every API call
  - AC-5: `assemble_context` hard-slices to ≤3 images before encoding
  - AC-6: OPEN breaker → SSE cooldown error event with remaining seconds

## Test Plan Overview

Two test files cover US_023:

1. **`backend/tests/test_circuit_breaker.py`** — white-box tests of `CircuitBreaker` state machine, `check_or_raise()`, `record_success()`, `record_failure()`, `remaining_cooldown_secs()`, and the module-level singleton
2. **`backend/tests/test_circuit_breaker_integration.py`** — integration tests of `ClaudeProvider` with the circuit breaker: max_tokens clamping, image cap, and SSE cooldown error path

All tests use `unittest.mock.patch` to isolate the singleton and SDK clients. Time is frozen using `unittest.mock.patch("circuit_breaker.time")` for deterministic cooldown tests.

## Dependent Tasks

None.

## Components Under Test

| Component | Type | File Path | Responsibilities |
|-----------|------|-----------|------------------|
| `CircuitBreaker` | class | `backend/circuit_breaker.py` | State machine, locking, thresholds |
| `get_circuit_breaker` | function | `backend/circuit_breaker.py` | Singleton accessor |
| `ClaudeProvider.generate()` | method | `backend/claude_provider.py` | Token cap + circuit breaker sync path |
| `ClaudeProvider.stream()` | async generator | `backend/claude_provider.py` | Token cap + circuit breaker async path + SSE cooldown |
| `ClaudeProvider.assemble_context()` | method | `backend/claude_provider.py` | Defensive image cap |
| `Settings.max_output_tokens` | field | `backend/config.py` | Token budget config |

## Test Cases — CircuitBreaker State Machine

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-001 | positive | CLOSED: fn called and result returned | Fresh `CircuitBreaker` (CLOSED) | `call(fn)` where fn returns `"ok"` | Returns `"ok"` | return value == `"ok"`; `breaker.state == CLOSED`; `_consecutive_failures == 0` |
| TC-002 | positive | CLOSED: success resets failure counter | Breaker with 2 failures (below threshold) | `call(fn)` succeeds | Counter resets to 0, state stays CLOSED | `_consecutive_failures == 0` |
| TC-003 | negative | OPEN triggered after 3 consecutive APIStatusError | CLOSED breaker | 3 calls each raising `APIStatusError` | HTTPException(503) raised on 3rd call (failure counter hits threshold inside `_execute_call` before re-raising) | `breaker.state == OPEN`; `HTTPException.status_code == 503` |
| TC-004 | negative | OPEN blocks next call without invoking fn | OPEN breaker (state forced) | `call(fn)` | HTTPException(503) raised; fn NOT called | fn call count == 0; exception `detail` contains "30s" or remaining seconds |
| TC-005 | positive | HALF-OPEN: trial success → CLOSED | OPEN breaker with frozen time advanced ≥30 s | `call(fn)` succeeds | Breaker transitions OPEN → HALF-OPEN → CLOSED | `breaker.state == CLOSED`; `_consecutive_failures == 0` |
| TC-006 | negative | HALF-OPEN: trial failure → OPEN, cooldown restarted | OPEN breaker after 30 s | `call(fn)` raises `APIStatusError` | Breaker returns to OPEN; `_opened_at` refreshed | `breaker.state == OPEN`; `_opened_at` updated to new time |
| TC-007 | positive | `remaining_cooldown_secs()` returns correct value | OPEN breaker; time advanced 15 s | `remaining_cooldown_secs()` | Returns 15 | result == 15 |
| TC-008 | positive | `remaining_cooldown_secs()` returns 0 when CLOSED | CLOSED breaker | `remaining_cooldown_secs()` | Returns 0 | result == 0 |
| EC-001 | edge_case | Non-consecutive failures do not open breaker | CLOSED breaker | 3 failures with >60 s gap between each | Counter resets between failures; breaker stays CLOSED | `breaker.state == CLOSED` after third failure |
| EC-002 | edge_case | `AuthenticationError` does not increment counter | CLOSED breaker | `call(fn)` raises `anthropic.AuthenticationError` | Exception propagated; counter unchanged | `_consecutive_failures == 0`; `AuthenticationError` re-raised |
| EC-003 | edge_case | Non-qualifying exception does not increment counter | CLOSED breaker | `call(fn)` raises `ValueError` | `ValueError` propagated; counter unchanged | `_consecutive_failures == 0`; `ValueError` re-raised |
| EC-004 | edge_case | `APIConnectionError` counts as circuit-opening failure | CLOSED breaker | 3 calls each raising `APIConnectionError` | Breaker opens on 3rd failure | `breaker.state == OPEN` |
| TC-009 | positive | `check_or_raise()` does nothing on CLOSED | CLOSED breaker | `check_or_raise()` | Returns normally | No exception raised |
| TC-010 | negative | `check_or_raise()` raises HTTPException on OPEN | OPEN breaker | `check_or_raise()` | HTTPException(503) raised | `status_code == 503`; detail contains remaining seconds |
| TC-011 | positive | `record_success()` resets state to CLOSED | OPEN breaker (state forced) | `record_success()` | State transitions to CLOSED | `breaker.state == CLOSED`; counter == 0 |
| TC-012 | positive | `record_failure()` increments counter for qualifying exceptions | CLOSED breaker | `record_failure(APIStatusError(...))` | Counter increments | `_consecutive_failures == 1` |
| TC-013 | edge_case | `record_failure()` ignores non-qualifying exceptions | CLOSED breaker | `record_failure(ValueError())` | Counter unchanged | `_consecutive_failures == 0` |

## Test Cases — ClaudeProvider Integration

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-014 | positive | `generate()` passes `max_tokens = min(config, 8192)` when config < 8192 | `max_output_tokens=4096` in settings | `generate()` called | `messages.create` called with `max_tokens=4096` | captured `max_tokens` kwarg == 4096 |
| TC-015 | positive | `generate()` caps at 8192 when config > 8192 | `max_output_tokens=16384` in settings | `generate()` called | `messages.create` called with `max_tokens=8192` | captured `max_tokens` kwarg == 8192 |
| TC-016 | positive | `stream()` applies same token cap | `max_output_tokens=2048` in settings | `stream()` iterated | `messages.stream` called with `max_tokens=2048` | captured `max_tokens` kwarg == 2048 |
| TC-017 | positive | `assemble_context()` with 5 images returns ≤3 image blocks | 5 valid image paths (mocked `_encode_image`) | `assemble_context([], 5_paths)` | Returns content with 3 image blocks | `len([b for b in result if b["type"]=="image"]) == 3` |
| TC-018 | edge_case | `assemble_context()` with 2 images returns 2 image blocks | 2 valid image paths | `assemble_context([], 2_paths)` | All 2 images included | `len([b for b in result if b["type"]=="image"]) == 2` |
| TC-019 | negative | `stream()` with OPEN breaker yields SSE cooldown error | OPEN breaker (patched `get_circuit_breaker`); remaining == 15 | `stream()` iterated fully | Yields cooldown error event then `[DONE]` | tokens include `'"error":'` + `'15s'`; final token == `'data: [DONE]\n\n'` |
| TC-020 | positive | `stream()` calls `record_success()` on clean completion | CLOSED breaker mock; successful stream | `stream()` completes | `breaker.record_success()` called once | mock `record_success` call count == 1 |
| TC-021 | negative | `stream()` calls `record_failure()` on APIStatusError | CLOSED breaker mock; stream raises `APIStatusError` | `stream()` iterated | `breaker.record_failure()` called with the exception | mock `record_failure` call count == 1; arg is `APIStatusError` instance |

## AI Component Test Cases

**AI Requirements Covered:** AIR-O01 (token budget), AIR-O02 (circuit breaker), AIR-O04 (image payload)

| Test-ID | Type | Description | Input | Expected | Assertions |
|---------|------|-------------|-------|----------|------------|
| AI-001 | token_budget | Token cap enforced in generate() | `max_output_tokens=4096` | `max_tokens=4096` passed to SDK | SDK mock `create()` called with `max_tokens=4096` |
| AI-002 | token_budget | Token ceiling enforced (above 8192) | `max_output_tokens=99999` | `max_tokens=8192` passed to SDK | SDK mock called with `max_tokens=8192` |
| AI-003 | model_error | Circuit breaker opens on API 5xx | 3 `APIStatusError` failures | HTTPException(503) on 4th call | Breaker in OPEN state; 4th call raises 503 immediately |
| AI-004 | fallback | SSE stream yields cooldown error when OPEN | OPEN breaker, remaining=20 | SSE error event with `20s` | Yielded tokens match `data: {"error": "…20s…"}\n\n` then `data: [DONE]\n\n` |

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/tests/test_circuit_breaker.py` | State machine unit tests (TC-001 to TC-013) |
| CREATE | `backend/tests/test_circuit_breaker_integration.py` | ClaudeProvider integration tests (TC-014 to TC-021) |

## Mocking Strategy

| Dependency | Mock Type | Mock Behavior | Return Value |
|------------|-----------|---------------|--------------|
| `circuit_breaker.time.monotonic` | patch | Frozen / controllable float | `0.0`, `15.0`, `61.0`, etc. |
| `claude_provider.get_circuit_breaker` | patch | Return mock breaker | `MagicMock(spec=CircuitBreaker)` |
| `claude_provider.get_settings` | patch | Return `SimpleNamespace` | `SimpleNamespace(max_output_tokens=..., claude_model=..., anthropic_api_key=...)` |
| `claude_provider.anthropic.Anthropic` | patch | Mock SDK client | `MagicMock()` with `messages.create` returning mock response |
| `claude_provider.anthropic.AsyncAnthropic` | patch | Mock async SDK client | `AsyncMock()` with `messages.stream` returning mock async context |
| `ClaudeProvider._encode_image` | patch | Return valid image block | `{"type": "image", "source": {...}}` |

## AI Mocking Strategy

| Dependency | Mock Type | Mock Approach | Example Return |
|------------|-----------|---------------|----------------|
| Anthropic `messages.create` | MagicMock | Returns message with `content[0].text` | `MagicMock(content=[MagicMock(text="response")])` |
| Anthropic `messages.stream` | AsyncMock context manager | Yields text tokens from `text_stream` | `["token1", "token2"]` |
| `CircuitBreaker` (integration tests) | `MagicMock(spec=CircuitBreaker)` | `check_or_raise()` raises HTTPException or does nothing | Configurable per test |
