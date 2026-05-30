# Unit Test Plan — US_034: POST /chat SSE Streaming Endpoint

**Test file**: `backend/tests/test_chat_endpoint.py`
**Framework**: pytest 8.3.0 + pytest-asyncio 0.24.0 + httpx AsyncClient

---

## Coverage Matrix

| TC | Description | AC | Edge Case |
|----|------------|-----|-----------|
| TC-034-001 | message > 4096 chars → HTTP 422 | AC-6 | |
| TC-034-002 | missing message field → HTTP 422 | AC-1 | |
| TC-034-003 | modality outside Literal → HTTP 422 | AC-1 | |
| TC-034-004 | provider outside Literal enum → HTTP 422 | AC-1 | |
| TC-034-005 | provider passes Literal but registry raises → HTTP 400 | AC-4 | |
| TC-034-006 | SSE tokens + [DONE] delivered correctly | AC-2 | |
| TC-034-007 | text source → sources event after [DONE] with correct fields | AC-3 | |
| TC-034-008 | no results → sources event with empty array | AC-3 | No matching sources |
| TC-034-009 | image result → sources payload type=image with imageUrl | AC-3 | |
| TC-034-010 | fusion.search raises → HTTP 500 | AC-5 | Retrieval failure |
| TC-034-011 | embed_texts raises → HTTP 500, fusion never called | AC-5 | Embedding failure |
| TC-034-012 | first token delayed → timeout error SSE + [DONE] | | Provider timeout |
| TC-034-013 | no Accept header → JSON response with answer + sources | AC-2 | Non-SSE fallback |
| TC-034-014 | session_id omitted → valid request (field is optional) | AC-1 | |
| TC-034-015 | empty folders → _get_all_folder_names called, results passed to fusion | | Empty folders |

**Total: 15 tests**

---

## Mocking Strategy

All tests mock at the `routers.chat` module boundary:

- `routers.chat.registry` — mock `get_provider()` to return a `MagicMock` provider
- `routers.chat.embedder` — mock `embed_texts()` and `embed_text_for_image_search()` to return numpy zeros
- `routers.chat.fusion` — mock `search()` to return controlled results or raise
- `routers.chat._get_all_folder_names` — patched directly for TC-034-015
- `routers.chat._FIRST_TOKEN_TIMEOUT_S` — set to 0.01 for TC-034-012 to avoid 10s test delay

Provider `stream()` is modelled as an `async def _async_gen(*items)` helper that yields a fixed sequence of SSE lines.

---

## Notes

- **TC-034-012 reliability**: The timeout test patches `_FIRST_TOKEN_TIMEOUT_S` to 0.01s. The slow generator does `asyncio.sleep(15)`. `asyncio.wait_for` cancels the sleep and triggers TimeoutError within ~10ms.
- **TC-034-011 assertion placement**: `mock_fusion.search.assert_not_called()` is called OUTSIDE the `with` patch block — this is valid; mock call history persists after patch removal.
- **SSE parsing**: Tests parse SSE body by splitting on `\n` and filtering for `data: ` lines containing `"event"` to extract sources events.
