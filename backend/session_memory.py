"""
session_memory.py — Per-session conversation history store for the RAG pipeline (US_020).

Maintains the last 5 user-assistant exchange pairs per session in an in-memory dict.
Thread-safe: each session has its own lock; a registry lock protects session creation.

Session memory lives for the lifetime of the FastAPI process.
No TTL or persistence across server restarts.
"""

import threading

_MAX_EXCHANGES: int = 5  # maximum exchange pairs (each pair = user + assistant message)

# Module-level session state
_sessions: dict[str, list[dict]] = {}
_session_locks: dict[str, threading.Lock] = {}
_registry_lock = threading.Lock()


def _get_or_create_lock(session_id: str) -> threading.Lock:
    """Return the per-session lock, creating both the lock and history list if absent.

    Uses _registry_lock to make creation atomic.
    """
    with _registry_lock:
        if session_id not in _session_locks:
            _session_locks[session_id] = threading.Lock()
            _sessions[session_id] = []
        return _session_locks[session_id]


def get_session_history(session_id: str) -> list[dict]:
    """Return a snapshot of the conversation history for a session.

    The list contains alternating user and assistant message dicts, from oldest
    to most recent.  A new session returns an empty list.

    Args:
        session_id: Non-empty string identifying the session.

    Returns:
        Shallow copy of the stored history list.

    Raises:
        ValueError: If session_id is None or an empty string.
    """
    if not session_id:
        raise ValueError("session_id must be a non-empty string")

    lock = _get_or_create_lock(session_id)
    with lock:
        return list(_sessions[session_id])


def update_session_history(
    session_id: str,
    user_msg: dict,
    assistant_msg: dict,
) -> None:
    """Append a new exchange pair and evict the oldest if limit exceeded.

    After this call the stored list contains at most _MAX_EXCHANGES pairs
    (i.e. 2 * _MAX_EXCHANGES individual messages).

    Args:
        session_id:    Non-empty string identifying the session.
        user_msg:      Anthropic-format user message dict.
        assistant_msg: Anthropic-format assistant message dict.

    Raises:
        ValueError: If session_id is None or an empty string.
    """
    if not session_id:
        raise ValueError("session_id must be a non-empty string")

    lock = _get_or_create_lock(session_id)
    with lock:
        history = _sessions[session_id]
        history.append(user_msg)
        history.append(assistant_msg)

        # Evict oldest exchange pairs until within the cap
        max_messages = _MAX_EXCHANGES * 2
        excess = len(history) - max_messages
        if excess > 0:
            del history[:excess]
