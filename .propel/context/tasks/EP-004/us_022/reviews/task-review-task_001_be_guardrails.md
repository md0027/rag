# Implementation Analysis — task_001_be_guardrails (US_022)

## Completeness vs Acceptance Criteria

| AC | Status | Notes |
|----|--------|-------|
| AC-1 | ✅ | `_GUARDRAIL_CONTEXT_ONLY` contains the exact AC-1 literal; present in `_DEFAULT_SYSTEM_PROMPT`. |
| AC-2 | ✅ | `_GUARDRAIL_NO_DIAGNOSIS` contains the exact AC-2 literal; present in `_DEFAULT_SYSTEM_PROMPT`. |
| AC-3 | ✅ | `_GUARDRAIL_NO_HALLUCINATION` contains the exact AC-3 literal (including the fallback phrase "I cannot find this information in your notes."). |
| AC-4 | ✅ | `_GUARDRAIL_CITE_ALL` contains the exact AC-4 literal (including "No source found for this claim."). Supersedes the old `_CITATION_INSTRUCTION`. |
| AC-5 | ✅ | `_DEFAULT_SYSTEM_PROMPT = "\n\n".join([_PERSONA, _GUARDRAIL_NO_DIAGNOSIS, _GUARDRAIL_CONTEXT_ONLY, _GUARDRAIL_NO_HALLUCINATION, _GUARDRAIL_CITE_ALL])` — all four clauses + persona in one string; no overwrite possible. |
| AC-6 | ✅ | `tests/test_system_prompt.py` created with dedicated assert-in-prompt test per clause (see S2.1). |

## Edge Cases

| Edge case | Handling |
|-----------|----------|
| No-diagnosis before context-only | `_GUARDRAIL_NO_DIAGNOSIS` is 2nd item in `_DEFAULT_SYSTEM_PROMPT`; `_GUARDRAIL_CONTEXT_ONLY` is 3rd. `prompt.index(NO_DIAGNOSIS) < prompt.index(CONTEXT_ONLY)` holds by construction. |
| Custom prompt with all guardrails | `if custom:` branch returns `custom` directly after `missing == []` check. |
| Custom prompt missing clauses | `ConfigurationError` raised with count of missing clauses; operator can inspect. |
| `CUSTOM_SYSTEM_PROMPT` not set (None or empty) | `if custom:` falsy → returns `_DEFAULT_SYSTEM_PROMPT`. |
| `get_settings()` lru_cache | Ensures single read of `custom_system_prompt`; no per-call env lookups. |

## Breaking Change Note

`_CITATION_INSTRUCTION` removed; superseded by `_GUARDRAIL_CITE_ALL` (stronger and more specific).
`test_session_memory.py` TC-001 updated to assert the new literal substring.
