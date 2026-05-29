# Implementation Analysis — task_001_be_session_memory (US_020)

## Completeness vs Acceptance Criteria

| AC | Status | Notes |
|----|--------|-------|
| AC-1 | ✅ | `build_system_prompt()` returns `_PERSONA + "\n\n" + _CITATION_INSTRUCTION`; the citation instruction literal matches the AC exactly. |
| AC-2 | ✅ | `generate()` wraps `system: str` into `[{"type":"text","text":system,"cache_control":{"type":"ephemeral"}}]` before passing to `messages.create()`. |
| AC-3 | ✅ | `get_session_history(session_id)` initialises an empty list on first call for that session; returns `[]` for new sessions. |
| AC-4 | ✅ | `generate(session_id=...)` calls `get_session_history`, prepends history to messages: `full_messages = history + messages`. |
| AC-5 | ✅ | `update_session_history` appends pair then removes `excess = len(history) - _MAX_EXCHANGES * 2` messages from the front; list stays ≤ 10 messages = 5 pairs. |
| AC-6 | ✅ | Each session_id maps to its own list and lock; no shared state across sessions. |

## Edge Cases

| Edge case | Handling |
|-----------|----------|
| `session_id=None` or `""` | `ValueError("session_id must be a non-empty string")` raised before any lock. |
| New session first call | `_get_or_create_lock` atomically creates `_sessions[sid] = []`; `get_session_history` returns `list([]) = []`. |
| 6th exchange added (11th message) | `excess = 11 - 10 = 1`; but since exchanges come in pairs, `excess` will be `12 - 10 = 2`; `del history[:2]` removes oldest pair. |
| Concurrent same-session writes | `_registry_lock` serialises lock creation; per-session lock serialises `append + evict`. |
| `generate()` without session_id | `full_messages = messages`; session functions never called. |
| Empty messages list with session_id | `update_session_history` guard `if messages:` prevents storing empty user message. |

## Design Decisions

- **Flat list storage** (`[user, assistant, user, assistant, ...]`): Simpler than list-of-pairs; `get_session_history` returns a single list that can be directly concatenated with the current turn's messages.
- **Shallow copy in `get_session_history`**: Prevents callers from mutating the internal list, which would break isolation.
- **`_registry_lock` separate from session locks**: Avoids holding the registry lock while the (potentially longer) session operation runs; coarse lock only for dict manipulation.
- **`del history[:excess]`**: Single slice removal instead of a loop; atomic with the session lock held.
