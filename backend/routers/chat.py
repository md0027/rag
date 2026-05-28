"""
routers/chat.py — Chat API router stub.

Full implementation in EP-008 / US_034 (POST /chat SSE Streaming Endpoint).
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", status_code=501)
async def post_chat():
    """Stub: SSE streaming chat endpoint. Implemented in US_034."""
    return JSONResponse(
        status_code=501,
        content={"detail": "Not implemented. See US_034."},
    )
