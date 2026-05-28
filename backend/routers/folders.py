"""
routers/folders.py — Folders API router stub.

Full implementation in EP-008 / US_036 (Folders API & FastAPI App Initialization).
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/folders", tags=["folders"])


@router.get("", status_code=501)
async def get_folders():
    """Stub: list registered folders endpoint. Implemented in US_036."""
    return JSONResponse(
        status_code=501,
        content={"detail": "Not implemented. See US_036."},
    )
