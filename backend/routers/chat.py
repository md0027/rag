"""
routers/chat.py — Chat API router with full RAG pipeline (US_034).

Implements the POST /chat SSE streaming endpoint:
  1. Validates ChatRequest (AC-1, AC-6).
  2. Resolves the provider via ProviderRegistry (AC-4).
  3. Embeds the user query and calls fusion.search() for retrieval (AC-5).
  4. Assembles a RAG context message and streams the response token-by-token
     via FastAPI StreamingResponse (AC-2).
  5. Emits a final ``data: {"event":"sources","data":[...]}`` event after
     ``data: [DONE]`` (AC-3).

OWASP AC-6: user message is passed as a ``user`` role turn and never
interpolated into the system prompt (injection prevention).
Client-disconnect detection and provider timeout are handled inside the
``_rag_stream()`` async generator.
"""

import asyncio
import base64
import json
import logging
import os
from typing import Optional

import psycopg2
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

import embedder
import fusion
from claude_provider import build_system_prompt
from config import get_settings
from provider_registry import registry
from schemas import ChatRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])

_FIRST_TOKEN_TIMEOUT_S: float = 10.0


# ---------------------------------------------------------------------------
# Helper: discover all registered folder names from pg_tables
# ---------------------------------------------------------------------------


def _get_all_folder_names() -> list[str]:
    """Return all folder names that have a ``_text_vectors`` table in PostgreSQL.

    Used when ``ChatRequest.folders`` is empty to query across all registered
    folders (edge case — "search all").

    Returns an empty list when the database is unreachable so the caller can
    decide to continue with empty results rather than crashing.
    """
    try:
        dsn = get_settings().database_url
        conn = psycopg2.connect(dsn)
        cur = conn.cursor()
        cur.execute(
            "SELECT tablename FROM pg_tables WHERE tablename LIKE %s",
            ("%_text_vectors",),
        )
        rows = cur.fetchall()
        cur.close()
        conn.close()
        suffix = "_text_vectors"
        return [row[0][: -len(suffix)] for row in rows if row[0].endswith(suffix)]
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not enumerate folder tables: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Helper: build RAG context content blocks for the provider
# ---------------------------------------------------------------------------


def _build_rag_messages(
    sources_raw: list[dict],
    message: str,
    supports_vision: bool,
) -> list[dict]:
    """Assemble Anthropic-format user message with context from retrieved sources.

    Text results are formatted as ``[folder/file, p.N]`` headings followed by
    the chunk text.  Image results attach base64-encoded PNG blocks when the
    provider supports vision; a text label is always added for non-vision
    providers.

    Args:
        sources_raw:     Combined result list from ``fusion.search()``.
        message:         Original user query string.
        supports_vision: Whether the current provider accepts image content blocks.

    Returns:
        Single-element list with one ``{"role": "user", "content": [...]}`` dict.
    """
    text_results = [r for r in sources_raw if r.get("result_type") == "text"]
    image_results = [r for r in sources_raw if r.get("result_type") == "image"]

    if text_results:
        parts = [
            f"[{r['folder_name']}/{r['source_file']}, p.{r['page_num']}]\n{r['chunk_text']}"
            for r in text_results
        ]
        context_text = "\n\n".join(parts)
    else:
        context_text = "No relevant content found."

    content_blocks: list[dict] = [
        {"type": "text", "text": f"Context:\n{context_text}\n\nQuestion: {message}"}
    ]

    for r in image_results:
        image_path = r.get("source_file", "")
        # OWASP A01: reject paths with traversal sequences even from DB-sourced data
        if supports_vision and image_path and ".." not in image_path and os.path.isfile(image_path):
            try:
                with open(image_path, "rb") as fh:
                    b64 = base64.b64encode(fh.read()).decode()
                content_blocks.append(
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": b64,
                        },
                    }
                )
            except OSError as exc:
                logger.warning("Could not read image %s: %s", image_path, exc)
        label = (
            f"[Image from {r.get('folder_name', '')}/{r.get('source_file', '')}, "
            f"p.{r.get('page_num', '?')}]"
        )
        content_blocks.append({"type": "text", "text": label})

    return [{"role": "user", "content": content_blocks}]


# ---------------------------------------------------------------------------
# Helper: build serialisable sources payload for the SSE event (AC-3)
# ---------------------------------------------------------------------------


def _build_sources_payload(sources_raw: list[dict]) -> list[dict]:
    """Convert raw retrieval results to the sources SSE event payload (AC-3).

    Text sources include ``chunkText`` (first 200 chars).
    Image sources include ``imageUrl`` constructed as a relative API path.

    Args:
        sources_raw: Combined result list from ``fusion.search()``.

    Returns:
        JSON-serialisable list of source dicts.
    """
    payload: list[dict] = []
    for r in sources_raw:
        rtype = r.get("result_type", "text")
        if rtype == "text":
            payload.append(
                {
                    "type": "text",
                    "folder": r.get("folder_name", ""),
                    "file": r.get("source_file", ""),
                    "page": r.get("page_num"),
                    "chunkText": r.get("chunk_text", "")[:200],
                }
            )
        else:
            folder = r.get("folder_name", "")
            fname = r.get("source_file", "")
            payload.append(
                {
                    "type": "image",
                    "folder": folder,
                    "file": fname,
                    "page": r.get("page_num"),
                    "imageUrl": f"/images/{folder}/{fname}",
                }
            )
    return payload


# ---------------------------------------------------------------------------
# Core streaming generator with disconnect + timeout handling
# ---------------------------------------------------------------------------


async def _rag_stream(
    provider,
    messages: list[dict],
    system: str,
    session_id: Optional[str],
    sources_payload: list[dict],
    http_request: Request,
) -> AsyncGenerator[str, None]:
    """Async generator that relays provider SSE tokens and appends the sources event.

    Token relay (AC-2):
        Each chunk from ``provider.stream()`` is yielded immediately.
        A disconnect check runs before every iteration so that abandoned
        connections do not waste API quota (edge case).

    First-token timeout (edge case):
        ``asyncio.wait_for`` wraps the first ``__anext__`` call with a 10 s
        deadline.  On timeout an error SSE event is yielded and the generator
        returns.

    Sources event (AC-3):
        After the provider generator is exhausted (including its own
        ``data: [DONE]`` sentinel), a ``{"event":"sources","data":[...]}``
        SSE event is appended so the frontend sidebar can populate citations.

    Args:
        provider:        Resolved ``BaseProvider`` instance.
        messages:        RAG-augmented Anthropic-format message list.
        system:          System prompt string.
        session_id:      Optional conversation memory session key.
        sources_payload: Pre-built sources list for the trailing SSE event.
        http_request:    FastAPI ``Request`` used for ``is_disconnected()`` poll.
    """
    gen = provider.stream(messages, system, session_id=session_id)
    first = True
    try:
        while True:
            if await http_request.is_disconnected():
                logger.info("Chat SSE: client disconnected — closing stream.")
                return

            try:
                if first:
                    chunk = await asyncio.wait_for(
                        gen.__anext__(), timeout=_FIRST_TOKEN_TIMEOUT_S
                    )
                    first = False
                else:
                    chunk = await gen.__anext__()
            except StopAsyncIteration:
                break
            except asyncio.TimeoutError:
                logger.warning(
                    "Chat SSE: provider did not yield first token within %.0fs.",
                    _FIRST_TOKEN_TIMEOUT_S,
                )
                yield 'data: {"event":"error","message":"Provider timeout"}\n\n'
                yield "data: [DONE]\n\n"
                return

            yield chunk

    except Exception as exc:  # noqa: BLE001
        logger.error("Chat SSE: stream error: %s", exc, exc_info=True)
        error_payload = json.dumps({"error": "Stream interrupted"})
        yield f"data: {error_payload}\n\n"
        yield "data: [DONE]\n\n"
        return

    # AC-3: emit sources event after [DONE]
    sources_event = json.dumps({"event": "sources", "data": sources_payload})
    yield f"data: {sources_event}\n\n"


# ---------------------------------------------------------------------------
# Route handler
# ---------------------------------------------------------------------------


@router.post("")
async def post_chat(
    request: ChatRequest,
    http_request: Request,
    accept: str = Header(default=""),
):
    """SSE streaming chat endpoint with full RAG pipeline (US_034).

    Resolves the provider, embeds the query, retrieves context via
    ``fusion.search()``, assembles a RAG prompt, and streams the response
    token-by-token.  A sources SSE event is appended after ``[DONE]``.

    HTTP 400: unknown provider name (AC-4).
    HTTP 422: invalid ChatRequest fields (AC-1, AC-6).
    HTTP 500: retrieval pipeline exception (AC-5).
    """
    # AC-4: resolve provider; unknown name → HTTP 400
    try:
        provider = registry.get_provider(request.provider)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown provider: {request.provider}",
        )

    system = build_system_prompt()

    # AC-5: embed query
    try:
        text_vec = embedder.embed_texts([request.message])[0]
        image_vec = None
        if request.modality in ("images", "both"):
            image_vec = embedder.embed_text_for_image_search(request.message)
    except Exception as exc:  # noqa: BLE001
        logger.error("Embedding failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Embedding service unavailable.")

    # AC-5: resolve folder scope (empty = all registered folders)
    folder_names: list[str] = list(request.folders)
    if not folder_names:
        folder_names = _get_all_folder_names()

    # AC-5: retrieval — no generation if this raises
    sources_raw: list[dict] = []
    if folder_names:
        try:
            sources_raw = fusion.search(
                query=request.message,
                text_query_vec=text_vec,
                folder_names=folder_names,
                top_k=5,
                modality=request.modality,
                image_query_vec=image_vec,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Retrieval failed: %s", exc, exc_info=True)
            raise HTTPException(status_code=500, detail="Retrieval service unavailable.")
    # else: no folders registered → empty sources, still call provider (AC edge case)

    # Build RAG context messages and sources payload
    messages = _build_rag_messages(sources_raw, request.message, provider.supports_vision())
    sources_payload = _build_sources_payload(sources_raw)

    # AC-2: SSE streaming path
    if "text/event-stream" in accept:
        return StreamingResponse(
            _rag_stream(
                provider,
                messages,
                system,
                request.session_id,
                sources_payload,
                http_request,
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    # Non-SSE fallback — full JSON response
    answer = provider.generate(messages, system, session_id=request.session_id)
    return JSONResponse(content={"answer": answer, "sources": sources_payload})

