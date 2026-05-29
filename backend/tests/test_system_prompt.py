"""
test_system_prompt.py — Unit tests for build_system_prompt() guardrail clauses (US_022, AC-6).

Each of the four safety guardrail clauses has a dedicated assert-in-prompt test that
fails if the clause is removed or rephrased, providing a regression guard against
accidental guardrail degradation.

Coverage:
  TC-001  Context-only clause (AC-1) present in default prompt
  TC-002  No-diagnosis clause (AC-2) present in default prompt
  TC-003  No-hallucination clause (AC-3) present in default prompt
  TC-004  Cite-all clause (AC-4) present in default prompt
  TC-005  Radiology persona text present (AC-5 co-presence)
  TC-006  All four guardrails present simultaneously in one call
  TC-007  No-diagnosis clause appears before context-only clause (ordering edge case)
  TC-008  Custom prompt with all guardrails → returned as-is
  TC-009  Custom prompt missing one clause → ConfigurationError
  TC-010  Custom prompt missing multiple clauses → ConfigurationError
  TC-011  Empty custom_system_prompt (falsy) → default prompt
  TC-012  None custom_system_prompt → default prompt
  TC-013  Constant _DEFAULT_SYSTEM_PROMPT contains each guardrail (regression guard)
  TC-014  build_system_prompt() returns str
"""

import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from claude_provider import (
    ConfigurationError,
    _ALL_GUARDRAILS,
    _DEFAULT_SYSTEM_PROMPT,
    _GUARDRAIL_CITE_ALL,
    _GUARDRAIL_CONTEXT_ONLY,
    _GUARDRAIL_NO_DIAGNOSIS,
    _GUARDRAIL_NO_HALLUCINATION,
    _PERSONA,
    build_system_prompt,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _settings(custom: str | None = None):
    return SimpleNamespace(
        anthropic_api_key="sk-ant-test",
        claude_model="claude-haiku-4-5-20251001",
        custom_system_prompt=custom,
    )


def _default_prompt() -> str:
    with patch("claude_provider.get_settings", return_value=_settings()):
        return build_system_prompt()


# ---------------------------------------------------------------------------
# TC-001 — context-only clause present
# ---------------------------------------------------------------------------


def test_prompt_contains_context_only_clause():
    """TC-001: AC-1 literal present — fails if clause is removed or rephrased."""
    prompt = _default_prompt()
    assert (
        "Answer ONLY from the provided context. Do NOT use any external knowledge, "
        "training data, or general medical knowledge not present in the retrieved notes."
    ) in prompt


# ---------------------------------------------------------------------------
# TC-002 — no-diagnosis clause present
# ---------------------------------------------------------------------------


def test_prompt_contains_no_diagnosis_clause():
    """TC-002: AC-2 literal present — fails if clause is removed or rephrased."""
    prompt = _default_prompt()
    assert (
        "NEVER provide clinical diagnoses, treatment recommendations, prognostic statements, "
        "or clinical decisions. Your role is to summarise and cite what is written in the "
        "user's own notes — nothing more."
    ) in prompt


# ---------------------------------------------------------------------------
# TC-003 — no-hallucination clause present
# ---------------------------------------------------------------------------


def test_prompt_contains_no_hallucination_clause():
    """TC-003: AC-3 literal present — fails if clause is removed or rephrased."""
    prompt = _default_prompt()
    assert (
        "Do NOT fabricate, infer, or extrapolate information that is not explicitly stated "
        "in the provided context chunks. If the answer cannot be found in the context, say: "
        "'I cannot find this information in your notes.'"
    ) in prompt


# ---------------------------------------------------------------------------
# TC-004 — cite-all clause present
# ---------------------------------------------------------------------------


def test_prompt_contains_cite_all_clause():
    """TC-004: AC-4 literal present — fails if clause is removed or rephrased."""
    prompt = _default_prompt()
    assert (
        "Every factual claim in your response MUST be followed by a source citation in the "
        "format [folder_name/filename, page X]. If you include a claim you cannot cite from "
        "the provided context, explicitly state: 'No source found for this claim.'"
    ) in prompt


# ---------------------------------------------------------------------------
# TC-005 — persona text present
# ---------------------------------------------------------------------------


def test_prompt_contains_persona():
    """TC-005: Radiology study assistant persona present alongside guardrails (AC-5)."""
    prompt = _default_prompt()
    assert "radiology study assistant" in prompt


# ---------------------------------------------------------------------------
# TC-006 — all four guardrails present simultaneously
# ---------------------------------------------------------------------------


def test_all_guardrails_present_simultaneously():
    """TC-006: Single build_system_prompt() call contains all four guardrail clauses."""
    prompt = _default_prompt()
    for clause in _ALL_GUARDRAILS:
        assert clause in prompt, f"Missing guardrail clause: {clause[:60]}..."


# ---------------------------------------------------------------------------
# TC-007 — no-diagnosis appears before context-only (ordering edge case)
# ---------------------------------------------------------------------------


def test_no_diagnosis_before_context_only():
    """TC-007: prompt.index(NO_DIAGNOSIS) < prompt.index(CONTEXT_ONLY)."""
    prompt = _default_prompt()
    assert prompt.index(_GUARDRAIL_NO_DIAGNOSIS) < prompt.index(_GUARDRAIL_CONTEXT_ONLY)


# ---------------------------------------------------------------------------
# TC-008 — custom prompt with all guardrails → returned as-is
# ---------------------------------------------------------------------------


def test_custom_prompt_with_all_guardrails_returned():
    """TC-008: Custom prompt containing all four clauses is returned unchanged."""
    custom = " | ".join([_PERSONA] + list(_ALL_GUARDRAILS) + ["extra instructions"])
    with patch("claude_provider.get_settings", return_value=_settings(custom)):
        result = build_system_prompt()
    assert result == custom


# ---------------------------------------------------------------------------
# TC-009 — custom prompt missing one clause → ConfigurationError
# ---------------------------------------------------------------------------


def test_custom_prompt_missing_one_clause_raises():
    """TC-009: Custom prompt without context-only clause → ConfigurationError."""
    # Include everything except _GUARDRAIL_CONTEXT_ONLY
    custom = "\n\n".join(
        [_PERSONA, _GUARDRAIL_NO_DIAGNOSIS,
         _GUARDRAIL_NO_HALLUCINATION, _GUARDRAIL_CITE_ALL]
    )
    with patch("claude_provider.get_settings", return_value=_settings(custom)):
        with pytest.raises(ConfigurationError):
            build_system_prompt()


# ---------------------------------------------------------------------------
# TC-010 — custom prompt missing multiple clauses → ConfigurationError
# ---------------------------------------------------------------------------


def test_custom_prompt_missing_multiple_raises():
    """TC-010: Custom prompt with only persona → ConfigurationError (4 missing)."""
    with patch("claude_provider.get_settings", return_value=_settings(_PERSONA)):
        with pytest.raises(ConfigurationError, match="4 required guardrail"):
            build_system_prompt()


# ---------------------------------------------------------------------------
# TC-011 — empty custom_system_prompt uses default
# ---------------------------------------------------------------------------


def test_empty_custom_prompt_uses_default():
    """TC-011: custom_system_prompt='' (falsy) → default safe prompt returned."""
    with patch("claude_provider.get_settings", return_value=_settings("")):
        result = build_system_prompt()
    assert result == _DEFAULT_SYSTEM_PROMPT


# ---------------------------------------------------------------------------
# TC-012 — None custom_system_prompt uses default
# ---------------------------------------------------------------------------


def test_none_custom_prompt_uses_default():
    """TC-012: custom_system_prompt=None → default safe prompt returned."""
    with patch("claude_provider.get_settings", return_value=_settings(None)):
        result = build_system_prompt()
    assert result == _DEFAULT_SYSTEM_PROMPT


# ---------------------------------------------------------------------------
# TC-013 — _DEFAULT_SYSTEM_PROMPT contains each guardrail constant (regression)
# ---------------------------------------------------------------------------


def test_default_system_prompt_constant_contains_all_guardrails():
    """TC-013: Module-level _DEFAULT_SYSTEM_PROMPT already has all guardrails baked in."""
    for clause in _ALL_GUARDRAILS:
        assert clause in _DEFAULT_SYSTEM_PROMPT, (
            f"_DEFAULT_SYSTEM_PROMPT is missing guardrail: {clause[:60]}..."
        )


# ---------------------------------------------------------------------------
# TC-014 — return type is str
# ---------------------------------------------------------------------------


def test_build_system_prompt_returns_string():
    """TC-014: build_system_prompt() returns a str instance."""
    assert isinstance(_default_prompt(), str)
