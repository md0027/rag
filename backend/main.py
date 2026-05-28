"""
main.py — Radiology RAG Backend
FastAPI application entry point (US_001 / US_002).
Router implementations are added in EP-008 (US_034, US_035, US_036).
"""

import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import get_settings
from routers import chat, folders, ingest

load_dotenv()

logger = logging.getLogger(__name__)

app = FastAPI(title="Radiology RAG API", version="1.0.0")

# CORS — allow the Vite dev server (TR-015 / FR-050)
# Origins resolved from config; falls back to localhost:5173 if config not yet loaded.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    allow_credentials=False,
)

# ── Router registration (AC-1) ────────────────────────────────────────────────
app.include_router(chat.router)
app.include_router(ingest.router)
app.include_router(folders.router)


@app.on_event("startup")
async def startup_event():
    """Validate configuration and ensure required local directories exist."""
    try:
        get_settings()  # raises ValidationError on bad/missing config (AC-3 edge case)
    except Exception as exc:
        logger.critical("Startup configuration error: %s", exc)
        raise

    # Ensure local data directory exists (NFR-010 — local storage only)
    os.makedirs("data/extracted_images", exist_ok=True)


@app.get("/health")
async def health():
    """Health check endpoint used by Docker Compose healthcheck directive."""
    return {"status": "ok", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

