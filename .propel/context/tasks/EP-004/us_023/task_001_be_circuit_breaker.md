# Task - task_001_be_circuit_breaker

## Requirement Reference
- User Story: US_023
- Story Location: .propel/context/tasks/EP-004/us_023/us_023.md
- Acceptance Criteria:
    - AC-1: Circuit breaker CLOSED state — normal call passes through; failure counter resets on success
    - AC-2: Circuit breaker OPEN state trigger — 3 consecutive failures within 60 s raise HTTPException(503)
    - AC-3: Circuit breaker HALF-OPEN recovery — after 30 s cooldown, one trial call; success → CLOSED, failure → OPEN restart
    - AC-4: `max_tokens=8192` hard cap — every `messages.create` / `messages.stream` call uses `min(config.max_output_tokens, 8192)`; callers cannot override higher
    - AC-5: Defensive image payload cap — `assemble_context` hard-slices `image_paths[:3]` before the encoding loop (independent defensive guard)
    - AC-6: User-friendly SSE cooldown error — when circuit is OPEN, `stream()` yields `data: {"error": "AI service temporarily unavailable. Please try again in Xs."}\n\n` then `data: [DONE]\n\n` (remaining seconds calculated dynamically)
- Edge Cases:
    - Only `APIStatusError` (5xx) and `APIConnectionError` increment failure counter; `AuthenticationError` (401) bypasses breaker and propagates immediately as 500
    - Non-consecutive failures (gap >60 s) reset the window; breaker does NOT open
    - Circuit breaker state machine protected by `threading.Lock` (race-condition safe)
    - `max_output_tokens` below 8192 honoured; cap is a ceiling not a fixed value
    - Image paths 0–3 items: all processed normally; cap only active when `len > 3`
    - Breaker state is in-memory only; server restart resets to CLOSED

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
| AI Gateway | Circuit Breaker (custom) | N/A |
| Vector Store | pgvector | 0.3.6 |

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | Yes |
| **AIR Requirements** | AIR-O01 (token budget), AIR-O02 (circuit breaker), AIR-O04 (payload budget) |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | `config.MAX_OUTPUT_TOKENS` (via `Settings.max_output_tokens`) |
| **Model Provider** | Anthropic |

## Task Overview

Create `backend/circuit_breaker.py` implementing a three-state (CLOSED → OPEN → HALF-OPEN) circuit breaker that wraps Anthropic API calls. Integrate the breaker into `ClaudeProvider.generate()` and `ClaudeProvider.stream()`. Add `max_output_tokens` to `Settings` and enforce the cap in both call sites. Add explicit defensive image cap in `assemble_context()`.

## Dependent Tasks

None — US_022 implementation is complete.

## Impacted Components

- **NEW** `backend/circuit_breaker.py` — state machine, module-level singleton `_circuit_breaker`
- **MODIFY** `backend/config.py` — add `max_output_tokens: int = Field(default=8192, ...)`
- **MODIFY** `backend/claude_provider.py` — integrate circuit breaker + max_tokens clamping + AC-5 cap + AC-6 SSE cooldown

## Implementation Plan

1. **Create `circuit_breaker.py`** — define `CircuitState` enum (`CLOSED`, `OPEN`, `HALF_OPEN`). Implement `CircuitBreaker` class with:
   - `_FAILURE_THRESHOLD = 3`, `_FAILURE_WINDOW_SECS = 60`, `_COOLDOWN_SECS = 30`
   - Instance state: `_state`, `_consecutive_failures`, `_last_failure_time`, `_opened_at`, `_lock`
   - `call(fn, *args, **kwargs)` — checks state under lock; delegates to `_execute_call`
   - `_execute_call` — runs `fn(*args, **kwargs)`, resets counter on success, increments on qualifying failure, transitions state accordingly
   - `remaining_cooldown_secs() -> int` — returns seconds left in cooldown (0 if not OPEN)
   - Module-level singleton: `_circuit_breaker = CircuitBreaker()`; expose via `get_circuit_breaker()`

2. **Add `max_output_tokens` to `config.py`** — `max_output_tokens: int = Field(default=8192, description="Hard ceiling on Claude response tokens (AC-4).")`

3. **Update `ClaudeProvider.generate()`** — replace hardcoded `max_tokens=8192` with `min(get_settings().max_output_tokens, 8192)`; wrap the `self._client.messages.create(...)` call in `get_circuit_breaker().call(lambda: self._client.messages.create(...))`; re-raise `HTTPException` to propagate the 503

4. **Update `ClaudeProvider.stream()`** — replace hardcoded `max_tokens=8192` with `min(get_settings().max_output_tokens, 8192)`; before entering the API stream, check `get_circuit_breaker()` state: if OPEN yield the cooldown SSE error and return; wrap the `async with self._async_client.messages.stream(...)` block; on `HTTPException(503)` from the breaker yield the cooldown error SSE (AC-6)

5. **Harden `assemble_context()`** — add `image_paths = list(image_paths[:_MAX_IMAGES])` at the top of the function body, before any loop, as an explicit defensive guard (AC-5 independent cap)

## Current Project State

```
backend/
  base_provider.py
  claude_provider.py       ← MODIFY
  config.py                ← MODIFY
  session_memory.py
  main.py
  routers/
    chat.py
    folders.py
    ingest.py
  tests/
    test_claude_provider.py
    test_session_memory.py
    test_streaming.py
    test_system_prompt.py
```

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/circuit_breaker.py` | Three-state circuit breaker with module-level singleton |
| MODIFY | `backend/config.py` | Add `max_output_tokens` field |
| MODIFY | `backend/claude_provider.py` | Integrate breaker, clamp max_tokens, harden image cap, add SSE cooldown error |

## External References

- [Anthropic Python SDK error types](https://github.com/anthropic-sdk/anthropic-sdk-python#error-handling)
- [Circuit Breaker pattern — Microsoft Cloud Design Patterns](https://docs.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker)

## Build Commands

```bash
cd backend
pip install -r requirements.txt
pytest tests/ -v
```

## Implementation Validation Strategy

- [ ] Unit tests pass for all circuit breaker state transitions
- [ ] `max_tokens` is always ≤ 8192 in every API call path
- [ ] `assemble_context` with 5 image paths returns ≤ 3 image content blocks
- [ ] [AI Tasks] Token budget enforcement verified (`max_output_tokens` config field honoured)
- [ ] [AI Tasks] Fallback logic tested — OPEN breaker yields 503 SSE error without calling API

## Implementation Checklist

- [ ] Create `backend/circuit_breaker.py` with `CircuitState` enum and `CircuitBreaker` class
- [ ] Implement CLOSED → OPEN transition after 3 failures within 60 s window
- [ ] Implement OPEN → HALF-OPEN after 30 s cooldown; HALF-OPEN → CLOSED on success; HALF-OPEN → OPEN on failure
- [ ] Only `APIStatusError` + `APIConnectionError` count as circuit-opening failures
- [ ] Add `max_output_tokens: int = Field(default=8192, ...)` to `Settings` in `config.py`
- [ ] Clamp `max_tokens` in `generate()` and `stream()` to `min(settings.max_output_tokens, 8192)`
- [ ] Wrap API calls in `generate()` and `stream()` with circuit breaker; yield SSE cooldown error when OPEN
- [ ] Add defensive `image_paths = list(image_paths[:_MAX_IMAGES])` guard at top of `assemble_context()`
