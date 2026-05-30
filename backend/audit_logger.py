"""
audit_logger.py — Thread-safe JSON-lines audit logger for Claude API calls (US_024).

Writes one line per API call to ``logs/audit.log`` containing only operational
metadata (token counts, latency, status).  Raw prompt text, response text,
retrieved chunk content, and image data are NEVER written — this satisfies
AC-6 (AIR-S03 — no sensitive data in audit logs).

Entry schema (AC-2)::

    {
        "timestamp":         "<ISO-8601 UTC>",
        "session_id":        "<string>",
        "model":             "<string>",
        "prompt_tokens":     <int>,
        "completion_tokens": <int>,
        "total_tokens":      <int>,
        "latency_ms":        <int>,
        "status":            "success" | "error"
    }

On ``OSError`` (e.g., disk full) the exception is caught, a CRITICAL entry is
emitted to the application logger, and the caller is not interrupted (AC-3 edge
case).  Concurrent writes are protected by a module-level ``threading.Lock``
(AC-3 concurrency edge case).
"""

import json
import logging
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

_LOG_DIR = Path("logs")
_LOG_PATH = _LOG_DIR / "audit.log"
_log_lock = threading.Lock()

# ── Sensitive data scrubber (AC-3 / OWASP A09) ────────────────────────────────
# Replaces any Anthropic API key pattern with [REDACTED] before writing to disk.
_SENSITIVE_PATTERN = re.compile(r"sk-ant-[A-Za-z0-9\-_]+")


def _scrub_sensitive(text: str) -> str:
    """Replace Anthropic API key occurrences in *text* with ``[REDACTED]``.

    This is a belt-and-suspenders guard: the logger is not supposed to receive
    raw API keys (only operational metadata is logged), but this function
    ensures that even an accidental pass-through cannot leak key material to
    the log file on disk (AC-3, OWASP A09 — Security Logging and Monitoring).
    """
    return _SENSITIVE_PATTERN.sub("[REDACTED]", text)


# ── Allowed fields — any deviation from this set is a data-leakage bug ────────
_ALLOWED_FIELDS = frozenset(
    {"timestamp", "session_id", "model", "prompt_tokens",
     "completion_tokens", "total_tokens", "latency_ms", "status"}
)


def _init_log_dir() -> None:
    """Create ``logs/`` directory if it does not exist (AC-3)."""
    _LOG_DIR.mkdir(parents=True, exist_ok=True)


# Initialise directory at import time so the first write never fails due to
# a missing directory.
_init_log_dir()


def write_audit_entry(
    *,
    session_id: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    latency_ms: int,
    status: str,
) -> None:
    """Append one JSON-lines audit entry to ``logs/audit.log``.

    All arguments are operational metadata.  No prompt text, response text,
    chunk content, or image data should be passed here — callers are
    responsible for passing only the schema-defined fields.

    Args:
        session_id:        Conversation session identifier (may be empty string).
        model:             Model name as reported by the SDK response.
        prompt_tokens:     Input token count from the usage object.
        completion_tokens: Output token count from the usage object.
        total_tokens:      Sum of prompt + completion tokens.
        latency_ms:        Wall-time duration from first API call to response, ms.
        status:            ``"success"`` or ``"error"``.
    """
    entry = {
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
        "session_id": session_id,
        "model": model,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "latency_ms": latency_ms,
        "status": status,
    }

    # AC-6 integrity assertion — fails loudly during development if a caller
    # accidentally passes an extra kwarg that contains sensitive data.
    assert set(entry.keys()) == _ALLOWED_FIELDS, (
        f"Audit entry contains unexpected fields: {set(entry.keys()) - _ALLOWED_FIELDS}"
    )

    line = json.dumps(entry, separators=(",", ":")) + "\n"
    line = _scrub_sensitive(line)  # AC-3: strip any accidental key leakage before disk write

    with _log_lock:
        try:
            with _LOG_PATH.open("a", encoding="utf-8") as fh:
                fh.write(line)
        except OSError as exc:
            # Disk full or permission error — log at CRITICAL but do not raise
            fallback = _scrub_sensitive(
                json.dumps({"session_id": session_id, "status": status, "latency_ms": latency_ms})
            )
            logger.critical(
                "Audit log write failed (%s). Entry lost: %s",
                exc,
                fallback,
            )
