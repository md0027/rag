# Task: task_001_be_streaming

## Summary

Implement `ClaudeProvider.stream()` (async SSE generator), `_sse_token()` helper,
text-only vision fallback, and update `routers/chat.py` to route SSE vs JSON responses
based on the `Accept` header (US_021).

## UI Impact

No

## Public API

| Symbol | Module | AC |
|--------|--------|----|
| `_sse_token(text: str) -> str` | `claude_provider.py` | AC-1, AC-5 |
| `ClaudeProvider.stream(messages, system, *, session_id=None)` | `claude_provider.py` | AC-1, AC-2, AC-5 |
| `BaseProvider.stream(messages, system, *, session_id=None)` | `base_provider.py` | AC-4 |
| `POST /chat` (SSE + JSON routing) | `routers/chat.py` | AC-1, AC-6 |

## Design

### `_sse_token(text)` (module-level in `claude_provider.py`)

```python
def _sse_token(text: str) -> str:
    return f"data: {text.replace(chr(10), chr(92) + 'n')}\n\n"
```
Escapes embedded `\n` in tokens so they do not break SSE framing.

### `ClaudeProvider.__init__` update

Add `self._async_client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)`.

### `ClaudeProvider.stream()` async generator

1. Build cached system block (same as `generate()`).
2. Prepend session history if `session_id` given.
3. Open `async with self._async_client.messages.stream(...)`.
4. `async for text in stream_ctx.text_stream:` → accumulate + `yield _sse_token(text)`.
5. After loop: `yield "data: [DONE]\n\n"` then update session history.
6. `except GeneratorExit:` → `return` (client disconnected, no error).
7. `except Exception as exc:` → log at ERROR with `exc.status_code` if present, then `yield 'data: {"error": "Generation failed"}\n\n'`.

### `BaseProvider.stream()` (abstract)

```python
@abstractmethod
async def stream(self, messages: list[dict], system: str, *, session_id: Optional[str] = None) -> AsyncIterator[str]:
    ...
```

### `routers/chat.py` update (AC-1, AC-3, AC-4, AC-6)

- Define `ChatRequest(BaseModel)` with `question: str`, `session_id: str = "default"`.
- `POST /chat` reads `Accept` header.
- Vision fallback: `image_paths = retrieved_images if provider.supports_vision() else []`
  (retrieval integration in US_034; AC-4 pattern shown via the check).
- SSE path: `return StreamingResponse(provider.stream(...), media_type="text/event-stream")`.
- Non-SSE path: `return JSONResponse({"answer": provider.generate(...)})`.

### Edge Cases

| Edge | Handling |
|------|---------|
| Client disconnects | `GeneratorExit` caught; returns silently |
| Empty token stream | `[DONE]` still emitted; no exception |
| `\n` in token | `_sse_token` escapes to `\\n` |
| `supports_vision() == False` | `image_paths` set to `[]` before `assemble_context` call |
| Exception mid-stream | `data: {"error": "Generation failed"}` yielded; logged at ERROR |

## Implementation Checklist

- [ ] Add `_sse_token()` module-level helper to `claude_provider.py`
- [ ] Add `self._async_client = anthropic.AsyncAnthropic(...)` to `ClaudeProvider.__init__`
- [ ] Implement `ClaudeProvider.stream()` async generator
- [ ] Add abstract `stream()` to `BaseProvider`
- [ ] Update `routers/chat.py` with SSE/JSON routing and vision-fallback pattern
- [ ] Patch `anthropic.AsyncAnthropic` in `test_claude_provider._make_provider()`

## Traceability

| Field | Value |
|-------|-------|
| Story | US_021 |
| Epic  | EP-003 |
| ACs covered | AC-1, AC-2, AC-3, AC-4, AC-5, AC-6 |
| Requirement tags | FR-030, AIR-005 |
