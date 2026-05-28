"""
routers/ingest.py — Ingestion API router stub.

Full implementation in EP-008 / US_035 (Background Ingestion API).
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("", status_code=501)
async def post_ingest():
    """Stub: background ingestion trigger endpoint. Implemented in US_035."""
    return JSONResponse(
        status_code=501,
        content={"detail": "Not implemented. See US_035."},
    )
