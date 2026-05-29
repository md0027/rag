"""
test_session_memory.py — Unit tests for session_memory.py and US_020 additions
to claude_provider.py (build_system_prompt, generate with caching and session history).

Coverage:
  TC-001  build_system_prompt contains citation instruction
  TC-002  build_system_prompt contains radiology persona
  TC-003  build_system_prompt returns str
  TC-004  generate passes system as cached content block
  TC-005  get_session_history new session returns []
  TC-006  get_session_history returns a copy (mutation-safe)
  TC-007  get_session_history None → ValueError
  TC-008  get_session_history "" → ValueError
  TC-009  generate prepends session history to messages
  TC-010  generate without session_id passes messages directly
  TC-011  update_session_history adds user+assistant pair
  TC-012  update_session_history 5 pairs → exactly 10 messages, no eviction
  TC-013  update_session_history 6th exchange evicts oldest pair
  TC-014  generate stores exchange in session history after response
  TC-015  session isolation — different session_ids do not share history
  TC-016  concurrent updates to same session do not raise and keep invariant
"""

import os
import sys
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

import session_memory as sm
from claude_provider import ClaudeProvider, build_system_prompt
from session_memory import (
    _MAX_EXCHANGES,
    get_session_history,
    update_session_history,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_FAKE_SETTINGS = SimpleNamespace(
    anthropic_api_key="sk-ant-test",
    claude_model="claude-haiku-4-5-20251001",
)


@pytest.fixture(autouse=True)
def reset_session_state():
    """Clear module-level session state before each test for isolation."""
    sm._sessions.clear()
    sm._session_locks.clear()
    yield
    sm._sessions.clear()
    sm._session_locks.clear()


def _make_provider(mock_client=None):
    if mock_client is None:
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text="assistant answer")]
        mock_client.messages.create.return_value = mock_response

    with patch("claude_provider.get_settings", return_value=_FAKE_SETTINGS), \
         patch("claude_provider.anthropic.Anthropic", return_value=mock_client), \
         patch("claude_provider.anthropic.AsyncAnthropic"):
        return ClaudeProvider(), mock_client


def _user_msg(text="What is a pneumothorax?"):
    return {"role": "user", "content": [{"type": "text", "text": text}]}


def _asst_msg(text="It is a collapsed lung."):
    return {"role": "assistant", "content": text}


# ---------------------------------------------------------------------------
# TC-001 — build_system_prompt contains citation instruction
# ---------------------------------------------------------------------------


def test_build_system_prompt_contains_citation_instruction():
    """TC-001: Citation guardrail literal present in returned string."""
    prompt = build_system_prompt()
    assert (
        "Every factual claim in your response MUST be followed by a source citation "
        "in the format [folder_name/filename, page X]."
    ) in prompt


# ---------------------------------------------------------------------------
# TC-002 — build_system_prompt contains persona
# ---------------------------------------------------------------------------


def test_build_system_prompt_contains_persona():
    """TC-002: Radiology study assistant persona text present."""
    prompt = build_system_prompt()
    assert "radiology study assistant" in prompt


# ---------------------------------------------------------------------------
# TC-003 — build_system_prompt returns str
# ---------------------------------------------------------------------------


def test_build_system_prompt_returns_string():
    """TC-003: Return type is str."""
    assert isinstance(build_system_prompt(), str)


# ---------------------------------------------------------------------------
# TC-004 — generate passes cached system block
# ---------------------------------------------------------------------------


def test_generate_passes_cached_system_block():
    """TC-004: messages.create receives system as a cached content block list."""
    provider, mock_client = _make_provider()
    system_text = "You are a radiology assistant."
    provider.generate([_user_msg()], system_text)

    call_kwargs = mock_client.messages.create.call_args.kwargs
    system_arg = call_kwargs["system"]
    assert isinstance(system_arg, list)
    assert len(system_arg) == 1
    assert system_arg[0]["type"] == "text"
    assert system_arg[0]["text"] == system_text
    assert system_arg[0]["cache_control"] == {"type": "ephemeral"}


# ---------------------------------------------------------------------------
# TC-005 — get_session_history new session returns []
# ---------------------------------------------------------------------------


def test_get_session_history_new_session_returns_empty():
    """TC-005: First call with a new session_id returns an empty list."""
    result = get_session_history("new-session-xyz")
    assert result == []


# ---------------------------------------------------------------------------
# TC-006 — get_session_history returns a copy
# ---------------------------------------------------------------------------


def test_get_session_history_returns_copy():
    """TC-006: Mutating the returned list does not affect internal state."""
    update_session_history("s1", _user_msg(), _asst_msg())
    history = get_session_history("s1")
    history.clear()  # mutate the returned copy
    assert len(get_session_history("s1")) == 2  # internal state unchanged


# ---------------------------------------------------------------------------
# TC-007 — get_session_history None raises ValueError
# ---------------------------------------------------------------------------


def test_get_session_history_none_raises():
    """TC-007: session_id=None raises ValueError."""
    with pytest.raises(ValueError, match="session_id must be a non-empty string"):
        get_session_history(None)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# TC-008 — get_session_history empty string raises ValueError
# ---------------------------------------------------------------------------


def test_get_session_history_empty_string_raises():
    """TC-008: session_id="" raises ValueError."""
    with pytest.raises(ValueError, match="session_id must be a non-empty string"):
        get_session_history("")


# ---------------------------------------------------------------------------
# TC-009 — generate prepends session history to messages
# ---------------------------------------------------------------------------


def test_generate_prepends_history_when_session_id_given():
    """TC-009: messages passed to messages.create = history + current messages."""
    prior_user = _user_msg("Prior question?")
    prior_asst = _asst_msg("Prior answer.")
    update_session_history("sess", prior_user, prior_asst)

    provider, mock_client = _make_provider()
    current = _user_msg("New question?")
    provider.generate([current], build_system_prompt(), session_id="sess")

    call_messages = mock_client.messages.create.call_args.kwargs["messages"]
    assert call_messages[0] == prior_user
    assert call_messages[1] == prior_asst
    assert call_messages[2] == current


# ---------------------------------------------------------------------------
# TC-010 — generate without session_id passes messages directly
# ---------------------------------------------------------------------------


def test_generate_no_session_passes_messages_directly():
    """TC-010: Without session_id, messages passed as-is."""
    provider, mock_client = _make_provider()
    msg = _user_msg()
    provider.generate([msg], "system")

    call_messages = mock_client.messages.create.call_args.kwargs["messages"]
    assert call_messages == [msg]


# ---------------------------------------------------------------------------
# TC-011 — update_session_history adds pair
# ---------------------------------------------------------------------------


def test_update_session_history_adds_pair():
    """TC-011: After one update, history has 2 messages (user + assistant)."""
    update_session_history("s2", _user_msg(), _asst_msg())
    assert len(get_session_history("s2")) == 2


# ---------------------------------------------------------------------------
# TC-012 — 5 pairs → exactly 10 messages, no eviction
# ---------------------------------------------------------------------------


def test_update_session_history_5_pairs_no_eviction():
    """TC-012: 5 exchange updates → exactly 10 stored messages."""
    for i in range(5):
        update_session_history("s3", _user_msg(f"q{i}"), _asst_msg(f"a{i}"))
    assert len(get_session_history("s3")) == 10


# ---------------------------------------------------------------------------
# TC-013 — 6th exchange evicts oldest pair
# ---------------------------------------------------------------------------


def test_update_session_history_6th_evicts_oldest():
    """TC-013: 6th update keeps history at 10 messages; first message is 2nd exchange's user."""
    for i in range(6):
        update_session_history("s4", _user_msg(f"q{i}"), _asst_msg(f"a{i}"))

    history = get_session_history("s4")
    assert len(history) == 10
    # The first message now belongs to the 2nd exchange (q1, not q0)
    assert history[0]["content"][0]["text"] == "q1"


# ---------------------------------------------------------------------------
# TC-014 — generate stores exchange in session history
# ---------------------------------------------------------------------------


def test_generate_stores_exchange_after_response():
    """TC-014: After generate with session_id, get_session_history returns the exchange."""
    provider, _ = _make_provider()
    msg = _user_msg("Show me the findings.")
    provider.generate([msg], "system", session_id="sess2")

    history = get_session_history("sess2")
    assert len(history) == 2
    assert history[0] == msg
    assert history[1]["role"] == "assistant"
    assert history[1]["content"] == "assistant answer"


# ---------------------------------------------------------------------------
# TC-015 — session isolation
# ---------------------------------------------------------------------------


def test_session_isolation_different_ids():
    """TC-015: Updates to session-A are not visible in session-B."""
    update_session_history("session-A", _user_msg("A question"), _asst_msg("A answer"))
    update_session_history("session-B", _user_msg("B question"), _asst_msg("B answer"))

    hist_a = get_session_history("session-A")
    hist_b = get_session_history("session-B")

    assert all("A" in str(m) for m in hist_a)
    assert all("B" in str(m) for m in hist_b)
    assert hist_a != hist_b


# ---------------------------------------------------------------------------
# TC-016 — concurrent updates same session
# ---------------------------------------------------------------------------


def test_concurrent_updates_same_session():
    """TC-016: 20 threads each add one exchange; no exception; invariant holds."""
    errors: list[Exception] = []

    def worker(i: int) -> None:
        try:
            update_session_history(
                "concurrent-sess",
                _user_msg(f"q{i}"),
                _asst_msg(f"a{i}"),
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == [], f"Thread errors: {errors}"
    history = get_session_history("concurrent-sess")
    # Invariant: never exceeds _MAX_EXCHANGES * 2 messages
    assert len(history) <= _MAX_EXCHANGES * 2
    # Invariant: history is a flat alternating list of even length
    assert len(history) % 2 == 0
