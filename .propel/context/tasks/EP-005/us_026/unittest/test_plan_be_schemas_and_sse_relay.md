# Test Plan — task_001_be_pydantic_schemas + task_002_be_sse_relay_and_router_update

## Requirement Reference
- User Story: US_026
- Tasks: task_001_be_pydantic_schemas, task_002_be_sse_relay_and_router_update
- AC covered: AC-1, AC-2, AC-3, AC-4, AC-5, AC-6

## Technology
| Layer | Tool | Version |
|-------|------|---------|
| Test runner | pytest | 8.3.0 |
| Async support | pytest-asyncio | 0.24.0 |
| HTTP test client | httpx + ASGITransport | 0.27.0 |
| Mocking | unittest.mock | stdlib |

## Test Files

| File | Scope |
|------|-------|
| `backend/tests/test_schemas.py` | Pydantic v2 models — AC-1, AC-2, AC-6 + edge cases |
| `backend/tests/test_sse_relay.py` | `stream_provider_response()` — AC-3, AC-4 + edge cases |
| `backend/tests/test_chat_router.py` | Chat endpoint integration — AC-5 + schema validation |

## Test Cases

### test_schemas.py

| ID | Name | Description | Type |
|----|------|-------------|------|
| TS-SC-001 | `test_chat_request_valid_defaults` | Valid body with only required fields → defaults applied | unit |
| TS-SC-002 | `test_chat_request_all_fields` | All four fields explicit → model validates correctly | unit |
| TS-SC-003 | `test_chat_request_invalid_modality` | `modality="video"` → `ValidationError` | unit |
| TS-SC-004 | `test_chat_request_extra_field_forbidden` | Extra field `"debug": true` → `ValidationError` | unit |
| TS-SC-005 | `test_chat_request_frozen_raises_on_mutation` | `req.provider = "ollama"` → `ValidationError` or `AttributeError` | unit |
| TS-SC-006 | `test_ingest_request_valid` | `folder_path="/data"` → validates | unit |
| TS-SC-007 | `test_ingest_request_extra_forbidden` | Extra field → `ValidationError` | unit |
| TS-SC-008 | `test_folder_register_request_valid` | `path="/data"` → validates | unit |
| TS-SC-009 | `test_ingest_status_response_eta_none` | `eta_seconds=None` → serialises to `null` in JSON | unit |
| TS-SC-010 | `test_ingest_status_response_valid` | All six fields → model_validate passes | unit |
| TS-SC-011 | `test_folder_meta_valid` | Five fields → validates | unit |
| TS-SC-012 | `test_folder_list_response_empty_list` | `folders=[]` → validates | unit |
| TS-SC-013 | `test_folder_list_response_nested` | `folders=[FolderMeta(...)]` → model_validate round-trip | unit |
| TS-SC-014 | `test_chat_request_empty_folders_valid` | `folders=[]` is valid (edge case) | unit |

### test_sse_relay.py

| ID | Name | Description | Type |
|----|------|-------------|------|
| TS-SR-001 | `test_relay_yields_all_provider_chunks` | Provider yields 3 chunks → relay yields same 3 chunks | unit (async) |
| TS-SR-002 | `test_relay_yields_immediately_no_buffering` | Each chunk yielded on the same iteration step — no accumulation | unit (async) |
| TS-SR-003 | `test_relay_handles_zero_length_chunk` | Provider yields `""` → relay yields `""` (pass-through) | unit (async) |
| TS-SR-004 | `test_relay_exception_yields_error_then_done` | Provider raises `RuntimeError` mid-stream → error SSE + `[DONE]` | unit (async) |
| TS-SR-005 | `test_relay_error_payload_is_valid_json` | Error event `data:` body is valid JSON with `"error"` key | unit (async) |
| TS-SR-006 | `test_relay_works_with_any_provider_subclass` | `DummyProvider(BaseProvider)` → relay iterates correctly | unit (async) |

### test_chat_router.py

| ID | Name | Description | Type |
|----|------|-------------|------|
| TS-CR-001 | `test_post_chat_unknown_provider_returns_400` | `"provider": "gpt4"` → HTTP 400 `{"detail": "Unknown provider: gpt4"}` | integration |
| TS-CR-002 | `test_post_chat_invalid_modality_returns_422` | `"modality": "video"` → HTTP 422 | integration |
| TS-CR-003 | `test_post_chat_extra_field_returns_422` | `"debug": true` in body → HTTP 422 | integration |
| TS-CR-004 | `test_post_chat_missing_required_field_returns_422` | Body missing `message` → HTTP 422 | integration |
| TS-CR-005 | `test_post_chat_non_sse_returns_json_answer` | Valid body, no SSE accept header → `{"answer": "..."}` | integration |
| TS-CR-006 | `test_post_chat_sse_returns_streaming_response` | Valid body + `Accept: text/event-stream` → 200 `text/event-stream` | integration |

## Coverage Targets

| Module | Min Coverage |
|--------|-------------|
| `schemas.py` | 95% |
| `sse_relay.py` | 90% |
| `routers/chat.py` | 85% |

## Fixtures Required

- `client` — existing `conftest.py` AsyncClient fixture
- `mock_registry_get_provider` — patch `routers.chat.registry.get_provider`
- `mock_claude_provider` — mock `ClaudeProvider` for router integration tests
- `DummyProvider` — inline `BaseProvider` subclass for relay tests
