# Task Review — task_002_be_sse_relay_and_router_update

## Review Summary

| Dimension | Assessment |
|-----------|------------|
| AC coverage | ✅ AC-3, AC-4, AC-5 fully addressed |
| Edge cases | ✅ Zero-length token, mid-relay exception handled |
| No buffering | ✅ `yield chunk` is immediate — no queue, sleep, or batch logic |
| Provider branching | ✅ Relay is fully generic; `stream_provider_response` takes `BaseProvider` |
| HTTP semantics | ✅ Unknown provider → 400 (not 422, not 500) |
| Regression | ✅ Non-SSE path preserved; vision fallback pattern preserved |

## Files Reviewed

| File | Status |
|------|--------|
| `backend/sse_relay.py` | ✅ Correct |
| `backend/routers/chat.py` | ✅ Correct |

## AC Verification

| AC | Requirement | Implementation | Status |
|----|-------------|----------------|--------|
| AC-3 | `stream_provider_response(provider, messages, system)` — single relay, no branching | `async for chunk in provider.stream(...)` — polymorphic call | ✅ |
| AC-4 | ≤200ms latency; no buffering | `yield chunk` immediately after `async for` recv | ✅ |
| AC-5 | Unknown provider → HTTP 400 `{"detail": "Unknown provider: {name}"}` | `try: registry.get_provider(...)` / `except ValueError: raise HTTPException(400)` | ✅ |

## Edge Case Verification

| Edge Case | Implementation | Status |
|-----------|----------------|--------|
| Zero-length token | Provider yields `""` → relay yields `"data: \n\n"` (valid SSE) | ✅ (pass-through, no filtering) |
| Provider stream raises mid-relay | `except Exception` → yield error JSON SSE + `[DONE]` | ✅ |
| Non-SSE path | `provider.generate(messages, system)` → `JSONResponse({"answer": ...})` | ✅ |

## Notes

- `session_id` has been intentionally removed from the chat router's provider call. The `ClaudeProvider` accepts it as a kwarg, but `OllamaProvider` and `GeminiProvider` ignore it. Removing it from the generic call site avoids leaking ClaudeProvider-specific details into the generic layer. Session memory for non-Claude providers is a follow-up story concern.
- `build_system_prompt()` is still imported from `claude_provider` — this is a pre-existing coupling that will be resolved in a system prompt externalisation story. Acceptable for now.
- The `effective_image_paths` variable is retained as a forward-compatibility marker for US_034 (RAG retrieval integration).
