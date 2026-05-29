# Task: task_001_be_session_memory

## Summary

Implement `backend/session_memory.py` (per-session conversation memory with threading safety)
and update `backend/claude_provider.py` with `build_system_prompt()`, prompt caching on the
`system` block, and session-history prepending inside `generate()` (US_020).

## UI Impact

No

## Public API

| Symbol | Module | AC |
|--------|--------|----|
| `build_system_prompt() -> str` | `claude_provider.py` | AC-1 |
| `ClaudeProvider.generate(messages, system, *, session_id=None) -> str` | `claude_provider.py` | AC-2, AC-4 |
| `get_session_history(session_id: str) -> list[dict]` | `session_memory.py` | AC-3, AC-6 |
| `update_session_history(session_id, user_msg, assistant_msg) -> None` | `session_memory.py` | AC-5, AC-6 |

## Design

### `session_memory.py`

**Storage model**:
- Module-level `_sessions: dict[str, list[dict]]` — flat alternating `[user, assistant, user, assistant, ...]`
- Module-level `_session_locks: dict[str, threading.Lock]` — one lock per session
- Module-level `_registry_lock: threading.Lock` — protects creation of new session entries

**`_get_or_create_lock(session_id)`** (private):
Acquires `_registry_lock`, creates session entry + per-session lock if absent, returns the lock.

**`get_session_history(session_id)`**:
- Raises `ValueError("session_id must be a non-empty string")` if falsy.
- Acquires per-session lock; returns a shallow copy of the history list.

**`update_session_history(session_id, user_msg, assistant_msg)`**:
- Raises `ValueError` if falsy session_id.
- Acquires per-session lock; appends `user_msg`, `assistant_msg`.
- Evicts from the front while `len(history) > _MAX_EXCHANGES * 2` (i.e., > 10 messages = 5 pairs).

### `claude_provider.py` changes

**New constants / function** (module-level):
```python
_PERSONA = "You are a radiology study assistant..."
_CITATION_INSTRUCTION = (
    "For every factual claim, you MUST cite the source using the format: "
    "Based on your notes [folder_name/filename, page X]:"
)

def build_system_prompt() -> str:
    return f"{_PERSONA}\n\n{_CITATION_INSTRUCTION}"
```

**`generate()` update**:
1. Convert `system: str` to cached block: `[{"type":"text","text":system,"cache_control":{"type":"ephemeral"}}]`
2. If `session_id` is not None: prepend `get_session_history(session_id)` to `messages`.
3. Call `messages.create(system=cached_block, messages=full_messages, ...)`.
4. After successful response: call `update_session_history(session_id, messages[-1], {"role":"assistant","content":text})` if `session_id` provided.

**`base_provider.py` update**:
Add `session_id: Optional[str] = None` keyword-only arg to the abstract `generate()` signature.

### Constants

- `_MAX_EXCHANGES = 5` in `session_memory.py`

### Edge Cases

| Edge | Handling |
|------|---------|
| `None` or empty `session_id` | `ValueError` raised before any lock acquisition |
| New session first call | Empty list initialised; `get_session_history` returns `[]` |
| 6th exchange added | Front 2 messages evicted; list stays at 10 items |
| Concurrent same-session writes | Per-session `threading.Lock` ensures atomic append+evict |

## Implementation Checklist

- [ ] Create `backend/session_memory.py` with `get_session_history`, `update_session_history`
- [ ] Add `build_system_prompt()` function to `claude_provider.py`
- [ ] Update `generate()`: cached system block (AC-2), session history prepend (AC-4), post-call update (AC-5)
- [ ] Update `base_provider.py` abstract `generate()` signature with `session_id` kwarg
- [ ] Import `get_session_history`, `update_session_history` in `claude_provider.py`

## Traceability

| Field | Value |
|-------|-------|
| Story | US_020 |
| Epic  | EP-003 |
| ACs covered | AC-1, AC-2, AC-3, AC-4, AC-5, AC-6 |
| Requirement tags | FR-028, FR-029, FR-031, AIR-002, AIR-004 |
