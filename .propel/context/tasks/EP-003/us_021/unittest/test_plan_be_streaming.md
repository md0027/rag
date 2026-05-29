# Test Plan — test_plan_be_streaming (US_021)

## Test File

`backend/tests/test_streaming.py`

## Test Strategy

- `_sse_token` is a pure function — tested directly.
- `ClaudeProvider.stream()` is an async generator — tested with `@pytest.mark.asyncio` and collected as `[t async for t in provider.stream(...)]`.
- `self._async_client.messages.stream(...)` is mocked as an async context manager with a `text_stream` async iterable.
- Vision fallback (AC-3, AC-4) tested via `assemble_context` with empty paths and a mock provider with `supports_vision() == False`.
- Chat endpoint (AC-1, AC-6) tested via `httpx.AsyncClient` using the conftest `client` fixture.
- Session memory interaction in `stream()` tested with the real `session_memory` module (patched `AsyncAnthropic`).

---

## Test Cases

### `_sse_token` helper

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-001 | `test_sse_token_basic` | `"hello"` → `"data: hello\n\n"`. |
| TC-002 | `test_sse_token_escapes_newline` | Token with `\n` → `"data: hello\\nworld\n\n"` (embedded newline escaped). |
| TC-003 | `test_sse_token_empty` | Empty string → `"data: \n\n"`. |

### `ClaudeProvider.stream()` — happy path (AC-1, AC-2)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-004 | `test_stream_yields_tokens_as_sse` | Mock stream emitting `["Hello", " world"]` → first two yielded items are `"data: Hello\n\n"` and `"data:  world\n\n"`. |
| TC-005 | `test_stream_yields_done_last` | Last yielded item is `"data: [DONE]\n\n"`. |
| TC-006 | `test_stream_empty_response_yields_done` | Mock stream with empty `text_stream` → only `"data: [DONE]\n\n"` yielded. |

### `ClaudeProvider.stream()` — error handling (AC-5)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-007 | `test_stream_exception_yields_error_event` | Mock stream raises `Exception` mid-iteration → last yielded item is `'data: {"error": "Generation failed"}\n\n'`. |
| TC-008 | `test_stream_exception_does_not_raise` | Same as TC-007 but verifies the generator exits without propagating the exception. |

### `ClaudeProvider.stream()` — session memory

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-009 | `test_stream_stores_exchange_after_done` | After consuming full stream, `get_session_history(session_id)` contains the exchange. |
| TC-010 | `test_stream_no_session_does_not_store` | Without `session_id`, `get_session_history("default")` returns `[]` after stream. |

### Vision fallback (AC-3, AC-4)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-011 | `test_assemble_context_empty_images_is_text_only` | `assemble_context(chunks, [])` returns only text blocks — no `type="image"` blocks. |
| TC-012 | `test_vision_fallback_strips_images_when_no_vision` | Mock provider with `supports_vision() = False` and `image_paths = ["img.png"]`; `effective_image_paths` is `[]`. |

### Chat endpoint — SSE vs JSON routing (AC-1, AC-6)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-013 | `test_chat_endpoint_sse_accept_returns_stream` | `POST /chat` with `Accept: text/event-stream` → response `Content-Type` contains `text/event-stream`. |
| TC-014 | `test_chat_endpoint_no_accept_returns_json` | `POST /chat` without `Accept: text/event-stream` → `200` JSON response with `"answer"` key. |

---

## Notes

- Async generator mocking uses a helper `_async_iter(items)` (an async generator function) for `text_stream`.
- `self._async_client.messages.stream(...)` mocked as: `mock_async_client.messages.stream.return_value` = an async context manager whose `__aenter__` returns a mock with `.text_stream = _async_iter(...)`.
- Chat endpoint tests patch `claude_provider.ClaudeProvider` entirely to avoid real API calls, while the `conftest.client` fixture provides the ASGI test client.
- `pytest.mark.asyncio` required on all async test functions (pytest-asyncio 0.24.0 strict mode).
