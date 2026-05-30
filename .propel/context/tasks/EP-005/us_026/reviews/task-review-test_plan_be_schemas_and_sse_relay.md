# Test Plan Review — test_plan_be_schemas_and_sse_relay

## Review Summary

| Dimension | Assessment |
|-----------|------------|
| Plan-to-implementation alignment | ✅ All 14+6+6 = 26 test cases implemented |
| AC coverage | ✅ AC-1, AC-2, AC-3, AC-4, AC-5, AC-6 all covered |
| Edge case coverage | ✅ All edge cases from US_026 have a test |
| Async tests | ✅ `@pytest.mark.asyncio` used correctly |
| Isolation | ✅ Router tests patch `registry.get_provider` — no real API calls |
| Schema mutation test | ✅ `pytest.raises((AttributeError, ValidationError))` covers both pydantic v1/v2 frozen variants |

## Test Files Verification

| File | Test Count | Status |
|------|------------|--------|
| `backend/tests/test_schemas.py` | 14 tests | ✅ |
| `backend/tests/test_sse_relay.py` | 6 tests | ✅ |
| `backend/tests/test_chat_router.py` | 6 tests | ✅ |

**Total: 26 tests**

## Test Plan Coverage

| ID | Plan Test | Implemented | Status |
|----|-----------|-------------|--------|
| TS-SC-001 | ChatRequest valid defaults | `test_chat_request_valid_defaults` | ✅ |
| TS-SC-002 | ChatRequest all fields | `test_chat_request_all_fields` | ✅ |
| TS-SC-003 | Invalid modality → ValidationError | `test_chat_request_invalid_modality` | ✅ |
| TS-SC-004 | Extra field → ValidationError | `test_chat_request_extra_field_forbidden` | ✅ |
| TS-SC-005 | Frozen → mutation error | `test_chat_request_frozen_raises_on_mutation` | ✅ |
| TS-SC-006 | IngestRequest valid | `test_ingest_request_valid` | ✅ |
| TS-SC-007 | IngestRequest extra forbidden | `test_ingest_request_extra_forbidden` | ✅ |
| TS-SC-008 | FolderRegisterRequest valid | `test_folder_register_request_valid` | ✅ |
| TS-SC-009 | eta_seconds None → null | `test_ingest_status_response_eta_none_serialises_to_null` | ✅ |
| TS-SC-010 | IngestStatusResponse all fields | `test_ingest_status_response_all_fields` | ✅ |
| TS-SC-011 | FolderMeta valid | `test_folder_meta_valid` | ✅ |
| TS-SC-012 | FolderListResponse empty list | `test_folder_list_response_empty_list` | ✅ |
| TS-SC-013 | FolderListResponse nested round-trip | `test_folder_list_response_nested_round_trip` | ✅ |
| TS-SC-014 | ChatRequest empty folders valid | `test_chat_request_empty_folders_valid` | ✅ |
| TS-SR-001 | Relay yields all chunks | `test_relay_yields_all_provider_chunks` | ✅ |
| TS-SR-002 | No buffering (one yield per chunk) | `test_relay_yields_chunks_one_at_a_time` | ✅ |
| TS-SR-003 | Zero-length chunk pass-through | `test_relay_passes_through_empty_chunk` | ✅ |
| TS-SR-004 | Exception → error SSE + DONE | `test_relay_exception_yields_error_then_done` | ✅ |
| TS-SR-005 | Error payload valid JSON | `test_relay_error_payload_is_valid_json` | ✅ |
| TS-SR-006 | Polymorphic relay (any provider) | `test_relay_works_with_any_provider_subclass` | ✅ |
| TS-CR-001 | Unknown provider → 400 | `test_post_chat_unknown_provider_returns_400` | ✅ |
| TS-CR-002 | Invalid modality → 422 | `test_post_chat_invalid_modality_returns_422` | ✅ |
| TS-CR-003 | Extra field → 422 | `test_post_chat_extra_field_returns_422` | ✅ |
| TS-CR-004 | Missing field → 422 | `test_post_chat_missing_required_field_returns_422` | ✅ |
| TS-CR-005 | Non-SSE → JSON answer | `test_post_chat_non_sse_returns_json_answer` | ✅ |
| TS-CR-006 | SSE → text/event-stream | `test_post_chat_sse_returns_streaming_response` | ✅ |

## Notes

- **TS-SC-005**: Uses `pytest.raises((AttributeError, ValidationError))` to accept both error types — Pydantic v2 raises `ValidationError` for frozen model mutations when using `model_config = ConfigDict(frozen=True)`.
- **test_chat_router.py** defines its own `client` fixture to ensure `ANTHROPIC_API_KEY` and `DATABASE_URL` are set before `main.app` is imported. The conftest fixture also sets these but ordering is test-module-specific.
- **TS-SR-002** verifies no buffering by counting total yields — if the relay batched chunks, yield_count would be less than 3.
- **TS-SR-003 and TS-SR-004** test edge cases that are not explicitly triggered by AC text but are specified in the US_026 Edge Cases section.

## Status: APPROVED

All test plan items implemented. US_026 complete.
