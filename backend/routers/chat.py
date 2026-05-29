"""
routers/chat.py — Chat API router.

Implements SSE streaming response (AC-1/AC-2/AC-5) and non-SSE JSON fallback
(AC-6) as required by US_021.  Full RAG pipeline integration (retrieval,
embedding, folder filtering) is added in EP-008 / US_034.
"""

from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from claude_provider import ClaudeProvider, build_system_prompt

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatRequest(BaseModel):
    question: str
    session_id: str = "default"


@router.post("")
async def post_chat(
    request: ChatRequest,
    accept: str = Header(default=""),
):
    """SSE streaming chat endpoint (US_021).

    Returns ``text/event-stream`` when the client sends ``Accept: text/event-stream``.
    Falls back to a plain JSON body ``{"answer": "..."}`` for non-SSE clients (AC-6).

    Retrieved image paths and text chunks are injected by US_034; for now the
    provider is called with the bare question as the sole user message.
    """
    provider = ClaudeProvider()
    system = build_system_prompt()

    # AC-4 vision fallback: strip images when provider does not support vision.
    # (retrieved_image_paths wired in US_034; pattern shown here for completeness)
    retrieved_image_paths: list[str] = []
    effective_image_paths = retrieved_image_paths if provider.supports_vision() else []  # noqa: F841

    messages = [
        {
            "role": "user",
            "content": [{"type": "text", "text": request.question}],
        }
    ]

    # AC-1: SSE streaming path
    if "text/event-stream" in accept:
        return StreamingResponse(
            provider.stream(messages, system, session_id=request.session_id),
            media_type="text/event-stream",
        )

    # AC-6: non-SSE fallback — full JSON response
    answer = provider.generate(messages, system, session_id=request.session_id)
    return JSONResponse(content={"answer": answer})
