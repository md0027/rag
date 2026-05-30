"""
test_gemini_provider.py — Unit tests for GeminiProvider (US_025, AC-3).

Coverage:
  TP-GM-001  Missing GEMINI_API_KEY → ValueError at init
  TP-GM-002  supports_vision() returns True
  TP-GM-003  generate() returns .text from model response
  TP-GM-004  generate() includes [SYSTEM] block first in prompt
  TP-GM-005  generate() includes [USER] message in prompt
  TP-GM-006  stream() yields SSE data then [DONE]
  TP-GM-007  Missing google-generativeai package → ImportError with pip hint
"""

import sys
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers / Fixtures
# ---------------------------------------------------------------------------


def _make_settings(gemini_api_key="test-key-abc", gemini_model="gemini-1.5-flash"):
    obj = MagicMock()
    obj.gemini_api_key = gemini_api_key
    obj.gemini_model = gemini_model
    return obj


def _make_genai_mock(response_text: str = "gemini answer"):
    """Return a mock that mimics the google.generativeai module."""
    genai_mock = MagicMock()
    model_instance = MagicMock()
    model_instance.generate_content.return_value.text = response_text
    genai_mock.GenerativeModel.return_value = model_instance
    return genai_mock


# ---------------------------------------------------------------------------
# TP-GM-001 — Missing GEMINI_API_KEY raises ValueError at init
# ---------------------------------------------------------------------------


def test_missing_api_key_raises_value_error():
    """TP-GM-001: Empty GEMINI_API_KEY → ValueError('GEMINI_API_KEY not configured')."""
    with patch("gemini_provider.get_settings", return_value=_make_settings(gemini_api_key=None)):
        from gemini_provider import GeminiProvider

        with pytest.raises(ValueError, match="GEMINI_API_KEY not configured"):
            GeminiProvider()


def test_empty_string_api_key_raises_value_error():
    """TP-GM-001b: Empty-string GEMINI_API_KEY is also treated as unconfigured."""
    with patch("gemini_provider.get_settings", return_value=_make_settings(gemini_api_key="")):
        from gemini_provider import GeminiProvider

        with pytest.raises(ValueError, match="GEMINI_API_KEY not configured"):
            GeminiProvider()


# ---------------------------------------------------------------------------
# TP-GM-002 — supports_vision() returns True
# ---------------------------------------------------------------------------


def test_supports_vision_is_true():
    """TP-GM-002: GeminiProvider.supports_vision() must return True (AC-3)."""
    genai_mock = _make_genai_mock()
    with (
        patch("gemini_provider.get_settings", return_value=_make_settings()),
        patch.dict(sys.modules, {"google.generativeai": genai_mock}),
    ):
        from gemini_provider import GeminiProvider

        provider = GeminiProvider()
    assert provider.supports_vision() is True


# ---------------------------------------------------------------------------
# TP-GM-003 — generate() returns .text from model response
# ---------------------------------------------------------------------------


def test_generate_returns_model_text():
    """TP-GM-003: generate() returns the .text attribute of the model response."""
    genai_mock = _make_genai_mock("radiology insight")
    with (
        patch("gemini_provider.get_settings", return_value=_make_settings()),
        patch.dict(sys.modules, {"google.generativeai": genai_mock}),
    ):
        from gemini_provider import GeminiProvider

        provider = GeminiProvider()
        result = provider.generate(
            messages=[{"role": "user", "content": "Describe pneumothorax"}],
            system="You are a radiology assistant.",
        )
    assert result == "radiology insight"


# ---------------------------------------------------------------------------
# TP-GM-004 — generate() includes [SYSTEM] block first
# ---------------------------------------------------------------------------


def test_generate_includes_system_as_first_part():
    """TP-GM-004: Prompt string must start with [SYSTEM] followed by the system text."""
    captured_prompts: list = []

    genai_mock = MagicMock()
    model_instance = MagicMock()

    def fake_generate(prompt):
        captured_prompts.append(prompt)
        resp = MagicMock()
        resp.text = "ok"
        return resp

    model_instance.generate_content.side_effect = fake_generate
    genai_mock.GenerativeModel.return_value = model_instance

    with (
        patch("gemini_provider.get_settings", return_value=_make_settings()),
        patch.dict(sys.modules, {"google.generativeai": genai_mock}),
    ):
        from gemini_provider import GeminiProvider

        provider = GeminiProvider()
        provider.generate(messages=[], system="Be a helpful assistant")

    prompt = captured_prompts[0]
    assert prompt.startswith("[SYSTEM]\nBe a helpful assistant")


# ---------------------------------------------------------------------------
# TP-GM-005 — generate() includes [USER] message in prompt
# ---------------------------------------------------------------------------


def test_generate_includes_user_message():
    """TP-GM-005: User message appears as [USER] block in the assembled prompt."""
    captured_prompts: list = []

    genai_mock = MagicMock()
    model_instance = MagicMock()

    def fake_generate(prompt):
        captured_prompts.append(prompt)
        resp = MagicMock()
        resp.text = "ok"
        return resp

    model_instance.generate_content.side_effect = fake_generate
    genai_mock.GenerativeModel.return_value = model_instance

    with (
        patch("gemini_provider.get_settings", return_value=_make_settings()),
        patch.dict(sys.modules, {"google.generativeai": genai_mock}),
    ):
        from gemini_provider import GeminiProvider

        provider = GeminiProvider()
        provider.generate(
            messages=[{"role": "user", "content": "What is PE?"}],
            system="sys",
        )

    prompt = captured_prompts[0]
    assert "[USER]\nWhat is PE?" in prompt


# ---------------------------------------------------------------------------
# TP-GM-006 — stream() yields SSE data then [DONE]
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stream_yields_text_then_done():
    """TP-GM-006: stream() emits a single data event then [DONE] sentinel."""
    genai_mock = _make_genai_mock("streamed gemini text")
    with (
        patch("gemini_provider.get_settings", return_value=_make_settings()),
        patch.dict(sys.modules, {"google.generativeai": genai_mock}),
    ):
        from gemini_provider import GeminiProvider

        provider = GeminiProvider()
        chunks = []
        async for chunk in provider.stream(messages=[], system="sys"):
            chunks.append(chunk)

    assert len(chunks) == 2
    assert chunks[0].startswith("data: ")
    assert "streamed gemini text" in chunks[0]
    assert chunks[1].strip() == "data: [DONE]"


# ---------------------------------------------------------------------------
# TP-GM-007 — Missing google-generativeai package → ImportError with pip hint
# ---------------------------------------------------------------------------


def test_missing_package_raises_import_error_with_pip_hint():
    """TP-GM-007: If google-generativeai is absent, ImportError mentions pip install."""
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "google.generativeai":
            raise ImportError("No module named 'google'")
        return real_import(name, *args, **kwargs)

    with (
        patch("gemini_provider.get_settings", return_value=_make_settings()),
        patch("builtins.__import__", side_effect=fake_import),
    ):
        # Remove cached module if present
        sys.modules.pop("gemini_provider", None)
        import importlib

        import gemini_provider as gm_mod
        importlib.reload(gm_mod)

        with pytest.raises(ImportError, match="pip install google-generativeai"):
            gm_mod.GeminiProvider()
