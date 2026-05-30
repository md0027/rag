# Task - task_002_be_sse_relay_and_router_update

## Requirement Reference
- User Story: US_026
- Story Location: .propel/context/tasks/EP-005/us_026/us_026.md
- Acceptance Criteria:
    - AC-3: `stream_provider_response(provider: BaseProvider, messages, system) -> AsyncGenerator` iterates any provider's `stream()` and yields each token as `"data: {token}\n\n"` — single shared relay, no provider-specific branching
    - AC-4: SSE token relay latency ≤ 200ms — no buffering, batching, or sleep between provider yield and SSE yield
    - AC-5: `ChatRequest.provider` unknown to `ProviderRegistry` → HTTP 400 `{"detail": "Unknown provider: {name}"}` before any generation
    - AC-6 (partial): `ChatRequest` (frozen) consumed by chat router — mutation raises `AttributeError`
- Edge Cases:
    - Zero-length token from provider → yield `"data: \n\n"` (valid SSE, React ignores)
    - Provider stream raises mid-relay → yield `"data: {\"error\":\"Stream interrupted\"}\n\n"` then `"data: [DONE]\n\n"` and exit
    - Unknown provider name → HTTP 400 (not 422); `ProviderRegistry.get_provider()` raises `ValueError`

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
| Backend | Python | 3.11 |
| Backend | FastAPI | 0.115.0 |
| Backend | Pydantic v2 | 2.9.2 |

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | Yes |
| **AIR Requirements** | NFR-004 (SSE latency ≤ 200ms) |
| **AI Pattern** | RAG / Streaming |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | Anthropic / Ollama / Google Gemini |

## Task Overview

Create `backend/sse_relay.py` containing the generic `stream_provider_response()` async generator function that relays tokens from any `BaseProvider.stream()` iterator to a FastAPI `StreamingResponse`. Update `backend/routers/chat.py` to use `ChatRequest` from `schemas.py`, `ProviderRegistry` for dynamic provider selection, and `stream_provider_response()` for the SSE path.

## Dependent Tasks

- `task_001_be_pydantic_schemas.md` — `ChatRequest` schema must exist before chat router update

## Impacted Components

- **CREATE** `backend/sse_relay.py` — generic SSE relay async generator
- **MODIFY** `backend/routers/chat.py` — replace hardcoded `ClaudeProvider` with `ProviderRegistry`, replace inline `ChatRequest` with schema import, use `stream_provider_response()`

## Implementation Plan

1. Create `backend/sse_relay.py`
2. Implement `async def stream_provider_response(provider, messages, system)` — iterate `provider.stream(...)` with `async for`; yield each chunk immediately (no buffering); handle exceptions with error SSE + `[DONE]` terminator
3. Update `backend/routers/chat.py`:
   - Remove the local `ChatRequest` class (replaced by `schemas.ChatRequest`)
   - Import `ChatRequest` from `schemas`
   - Import `registry` from `provider_registry`
   - Import `stream_provider_response` from `sse_relay`
   - On POST: call `registry.get_provider(request.provider)`; catch `ValueError` → `HTTPException(status_code=400)`
   - SSE path: use `stream_provider_response(provider, messages, system)` in `StreamingResponse`
   - Non-SSE path: call `provider.generate(messages, system)` (no session_id — that is a ClaudeProvider detail)

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/sse_relay.py` | Generic SSE relay async generator |
| MODIFY | `backend/routers/chat.py` | Use schemas, ProviderRegistry, sse_relay |

## Implementation Checklist

- [ ] `stream_provider_response()` yields each chunk without buffering (AC-3, AC-4)
- [ ] Exception in provider stream → error SSE event then `[DONE]`
- [ ] `chat.py` imports `ChatRequest` from `schemas` (removes local definition)
- [ ] `chat.py` resolves provider via `registry.get_provider(request.provider)`
- [ ] `ValueError` from registry → `HTTPException(status_code=400, detail=f"Unknown provider: {request.provider}")`
- [ ] SSE path uses `stream_provider_response()` — no provider-specific branching
- [ ] Non-SSE path calls `provider.generate()` directly
- [ ] `build_system_prompt()` still used for system prompt construction
