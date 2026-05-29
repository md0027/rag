# Test Plan — test_plan_be_guardrails (US_022)

## Test File

`backend/tests/test_system_prompt.py`  ← required by AC-6

## Test Strategy

- `build_system_prompt()` is a pure function (no DB, no network, no Pillow).
- The default path (`CUSTOM_SYSTEM_PROMPT` not set) is tested by calling `build_system_prompt()` directly with `get_settings.cache_clear()` to reset lru_cache between tests that mutate settings.
- The custom prompt path is tested by patching `claude_provider.get_settings`.
- Ordering edge case tested via `str.index()` comparison.

---

## Test Cases

### Default prompt — guardrail clause presence (AC-1 through AC-4, AC-5)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-001 | `test_prompt_contains_context_only_clause` | Exact AC-1 literal present in `build_system_prompt()`. |
| TC-002 | `test_prompt_contains_no_diagnosis_clause` | Exact AC-2 literal present. |
| TC-003 | `test_prompt_contains_no_hallucination_clause` | Exact AC-3 literal (including "I cannot find this information in your notes.") present. |
| TC-004 | `test_prompt_contains_cite_all_clause` | Exact AC-4 literal (including "No source found for this claim.") present. |
| TC-005 | `test_prompt_contains_persona` | Radiology persona text present (AC-5 co-presence). |
| TC-006 | `test_all_guardrails_present_simultaneously` | All four guardrail literals found in a single `build_system_prompt()` call. |
| TC-007 | `test_no_diagnosis_before_context_only` | `prompt.index(NO_DIAGNOSIS_CLAUSE) < prompt.index(CONTEXT_ONLY_CLAUSE)`. |

### Custom prompt override (edge case)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-008 | `test_custom_prompt_with_all_guardrails_returned` | Custom prompt containing all four clauses → returned as-is. |
| TC-009 | `test_custom_prompt_missing_one_clause_raises` | Custom prompt missing `_GUARDRAIL_CONTEXT_ONLY` → `ConfigurationError`. |
| TC-010 | `test_custom_prompt_missing_multiple_raises` | Custom prompt missing 2 clauses → `ConfigurationError` (count ≥ 2). |
| TC-011 | `test_empty_custom_prompt_uses_default` | `custom_system_prompt = ""` (falsy) → default prompt returned, no error. |
| TC-012 | `test_none_custom_prompt_uses_default` | `custom_system_prompt = None` → default prompt returned. |

### Regression guard — each guardrail in isolation

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-013 | `test_context_only_clause_is_regression_guarded` | Removing the exact string from `_DEFAULT_SYSTEM_PROMPT` would break TC-001 (verified by checking the constant). |
| TC-014 | `test_returns_string` | `build_system_prompt()` return type is `str`. |

---

## Notes

- AC-6 mandates a test per clause that "fails if the clause is removed or rephrased" — satisfied by TC-001–TC-004 which assert exact literal substrings.
- `get_settings` is patched at `claude_provider.get_settings` (the name bound in the module), not `config.get_settings`, to intercept calls correctly.
- Custom-prompt tests use `SimpleNamespace` for fake settings (same pattern as US_019/US_020 tests).
