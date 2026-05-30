# Task 004 — Create test_chat_endpoint.py

**Story**: US_034 — POST /chat SSE Streaming Endpoint
**File**: `backend/tests/test_chat_endpoint.py`
**Priority**: Must-do (S2)

## Test coverage plan

### Group 1: Schema validation (AC-1, AC-6)
1. `test_message_too_long_returns_422` — message >4096 chars → HTTP 422
2. `test_missing_message_returns_422` — missing `message` field → HTTP 422
3. `test_invalid_modality_returns_422` — `modality: "video"` → HTTP 422
4. `test_invalid_provider_returns_422` — `provider: "gpt-4"` → HTTP 422 (Literal enum)

### Group 2: Provider resolution (AC-4)
5. `test_unknown_provider_returns_400` — `provider: "unknown"` in registry → HTTP 400

### Group 3: SSE streaming (AC-2, AC-3)
6. `test_sse_delivers_tokens` — mock provider.stream() yields 3 tokens + [DONE]; assert SSE body
7. `test_sse_sources_event_after_done` — mock retrieval returns 1 text result; assert sources event follows [DONE]
8. `test_sse_empty_sources_when_no_results` — fusion.search returns []; sources event has empty array

### Group 4: Retrieval errors (AC-5)
9. `test_retrieval_exception_returns_500` — fusion.search raises ValueError → HTTP 500
10. `test_retrieval_not_called_when_provider_unknown` — provider unknown → HTTP 400 before retrieval

### Group 5: Disconnect & timeout
11. `test_client_disconnect_exits_stream` — is_disconnected() returns True after 1st token → stream ends
12. `test_provider_timeout_emits_error_event` — first token takes >10s → error event emitted

## Mocking strategy
- `pytest.fixture` for `TestClient(app)` (from `main.py`)
- Mock `fusion.search` via `unittest.mock.patch("routers.chat.fusion")`
- Mock `embedder.embed_texts` via `patch("routers.chat.embedder")`
- Mock `provider.stream` via `AsyncMock`
- Mock `request.is_disconnected()` via `AsyncMock(return_value=False/True)`
