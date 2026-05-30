# Task 003 — Rewrite chat.py — Full RAG Orchestration

**Story**: US_034 — POST /chat SSE Streaming Endpoint
**File**: `backend/routers/chat.py`
**Priority**: Core deliverable (AC-2, AC-3, AC-4, AC-5, AC-6)

## Orchestration Flow

```
POST /chat
  │
  ├─ Validate ChatRequest (Pydantic, AC-1 / AC-6)
  ├─ Resolve provider → HTTP 400 if unknown (AC-4)
  ├─ Embed query
  │     text_vec  = embedder.embed_texts([message])[0]           (384-dim)
  │     image_vec = embedder.embed_text_for_image_search(message) (512-dim, if modality needs images)
  ├─ Resolve folder scope
  │     if request.folders empty → query pg_tables for all _text_vectors tables
  ├─ fusion.search(query, text_vec, folder_names, modality, image_query_vec) → sources_raw
  │     → HTTP 500 if raises (sanitised message)
  ├─ Build RAG messages
  │     context_blocks = _build_rag_messages(sources_raw, message, provider.supports_vision())
  ├─ Build sources payload for SSE (AC-3)
  │     sources_payload = _build_sources_payload(sources_raw)
  └─ StreamingResponse(_rag_stream(...)) | JSONResponse fallback
```

## `_rag_stream()` generator (AC-2, AC-3, edge cases)
- Iterate `provider.stream(messages, system, session_id=session_id)`
- Per iteration: check `await req.is_disconnected()` → exit cleanly
- First token: wrapped in `asyncio.wait_for(..., timeout=10.0)`
  - TimeoutError → yield error event + [DONE] → return
- After iterator exhausted: yield `data: {sources_event}\n\n` (AC-3)

## RAG context message structure (AC-5)
```python
# Text context block
context_parts = [
    f"[{r['folder_name']}/{r['source_file']}, p.{r['page_num']}]\n{r['chunk_text']}"
    for r in text_results
]
context_text = "\n\n".join(context_parts) or "No relevant content found."

content_blocks = [{"type": "text", "text": f"Context:\n{context_text}\n\nQuestion: {message}"}]

# Image blocks (vision providers only)
for r in image_results:
    if provider.supports_vision():
        image_b64 = _load_image_b64(r["source_file"])
        content_blocks.append({
            "type": "image",
            "source": {"type": "base64", "media_type": "image/png", "data": image_b64}
        })
    content_blocks.append({"type": "text", "text": f"[Image from {r['folder_name']}/{r['source_file']}, p.{r['page_num']}]"})
```

## Sources payload structure (AC-3)
```python
[
  {"type": "text",  "folder": r["folder_name"], "file": r["source_file"], "page": r["page_num"], "chunkText": r["chunk_text"][:200]},
  {"type": "image", "folder": r["folder_name"], "file": r["source_file"], "page": r["page_num"], "imageUrl": f"/images/{r['folder_name']}/{r['source_file']}"},
]
```

## Empty folders → all folders
```python
async def _get_all_folder_names(database_url: str | None = None) -> list[str]:
    """Query pg_tables for all _text_vectors tables → extract folder names."""
    dsn = database_url or get_settings().database_url
    conn = psycopg2.connect(dsn)
    cur = conn.cursor()
    cur.execute("SELECT tablename FROM pg_tables WHERE tablename LIKE %s", ("%_text_vectors",))
    rows = cur.fetchall()
    conn.close()
    suffix = "_text_vectors"
    return [row[0][: -len(suffix)] for row in rows]
```

## Acceptance Criteria satisfied
- AC-1: ChatRequest + session_id field
- AC-2: SSE StreamingResponse with Content-Type text/event-stream
- AC-3: Sources event after [DONE]
- AC-4: Provider registry lookup + HTTP 400 on unknown
- AC-5: Retrieval pipeline called before generation
- AC-6: message validated ≤4096 chars; user turn never interpolated into system prompt
