# Test Plan — test_plan_be_session_memory (US_020)

## Test Files

- `backend/tests/test_session_memory.py` — all session_memory and claude_provider (US_020 additions)

## Test Strategy

- `session_memory` functions are pure Python with module-level state. Tests must reset module state between test runs using a `reset_state` fixture (clears `_sessions` and `_session_locks`).
- `build_system_prompt()` is a pure function — no mocking needed.
- `ClaudeProvider.generate()` session-related behaviour is tested with `patch("claude_provider.get_settings")` + `patch("claude_provider.anthropic.Anthropic")` as in US_019 tests.
- Concurrency test uses `threading.Thread` workers and asserts no data corruption.

---

## Test Cases

### `build_system_prompt` (AC-1)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-001 | `test_build_system_prompt_contains_citation_instruction` | Returned string contains `"For every factual claim, you MUST cite the source using the format: Based on your notes [folder_name/filename, page X]:"`. |
| TC-002 | `test_build_system_prompt_contains_persona` | Returned string contains "radiology study assistant" persona text. |
| TC-003 | `test_build_system_prompt_returns_string` | Return type is `str`. |

### `generate()` — cached system block (AC-2)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-004 | `test_generate_passes_cached_system_block` | `messages.create` receives `system=[{"type":"text","text":..., "cache_control":{"type":"ephemeral"}}]`. |

### `get_session_history` — new session (AC-3)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-005 | `test_get_session_history_new_session_returns_empty` | First call with a new session_id → `[]`. |
| TC-006 | `test_get_session_history_returns_copy` | Mutating the returned list does not affect the internal state. |
| TC-007 | `test_get_session_history_none_raises` | `session_id=None` → `ValueError`. |
| TC-008 | `test_get_session_history_empty_string_raises` | `session_id=""` → `ValueError`. |

### `generate()` — session history prepending (AC-4)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-009 | `test_generate_prepends_history_when_session_id_given` | `messages.create` receives `messages = [history_user, history_asst, current_user]`. |
| TC-010 | `test_generate_no_session_passes_messages_directly` | Without `session_id`, `messages.create` receives `messages` unchanged. |

### `update_session_history` — eviction (AC-5)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-011 | `test_update_session_history_adds_pair` | After one update, history contains 2 messages (user + assistant). |
| TC-012 | `test_update_session_history_5_pairs_no_eviction` | After 5 updates, history has exactly 10 messages. |
| TC-013 | `test_update_session_history_6th_evicts_oldest` | After 6 updates, history has exactly 10 messages; first user message is the 2nd exchange, not the 1st. |
| TC-014 | `test_generate_stores_exchange_after_response` | After `generate(session_id=...)`, `get_session_history` contains the user+assistant pair. |

### Session isolation (AC-6)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-015 | `test_session_isolation_different_ids` | Updates to `"session-A"` not visible in `"session-B"` and vice versa. |

### Concurrency

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-016 | `test_concurrent_updates_same_session` | 20 threads each add 1 exchange to the same session; final history ≤ 10 messages and no exception raised. |

---

## Notes

- Module-level state in `session_memory` requires isolation between tests. A `reset_state` autouse fixture calls `_sessions.clear()` and `_session_locks.clear()` before each test.
- TC-009 patches `fusion.session_memory.get_session_history` at the `claude_provider` module level to inject pre-seeded history without using the real session store.
- TC-016 validates atomicity under load; does not assert exact message ordering (non-deterministic), only that invariants hold.
