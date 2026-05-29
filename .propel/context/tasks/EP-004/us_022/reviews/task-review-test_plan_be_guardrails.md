# Test Implementation Analysis — test_plan_be_guardrails (US_022)

## Coverage vs Test Plan

| TC | Name | Status |
|----|------|--------|
| TC-001 | `test_prompt_contains_context_only_clause` | ✅ |
| TC-002 | `test_prompt_contains_no_diagnosis_clause` | ✅ |
| TC-003 | `test_prompt_contains_no_hallucination_clause` | ✅ |
| TC-004 | `test_prompt_contains_cite_all_clause` | ✅ |
| TC-005 | `test_prompt_contains_persona` | ✅ |
| TC-006 | `test_all_guardrails_present_simultaneously` | ✅ |
| TC-007 | `test_no_diagnosis_before_context_only` | ✅ |
| TC-008 | `test_custom_prompt_with_all_guardrails_returned` | ✅ |
| TC-009 | `test_custom_prompt_missing_one_clause_raises` | ✅ |
| TC-010 | `test_custom_prompt_missing_multiple_raises` | ✅ |
| TC-011 | `test_empty_custom_prompt_uses_default` | ✅ |
| TC-012 | `test_none_custom_prompt_uses_default` | ✅ |
| TC-013 | `test_default_system_prompt_constant_contains_all_guardrails` | ✅ |
| TC-014 | `test_build_system_prompt_returns_string` | ✅ |

## Test Quality Notes

- **AC-6 regression guard satisfied**: TC-001–TC-004 each assert the exact AC literal substring. Any rephrasing of a guardrail constant will break the corresponding test immediately, making accidental degradation impossible to miss.
- **Ordering test (TC-007)**: Uses `str.index()` directly (as specified in the edge-case test directive), not a positional index into a list. This verifies the runtime string, not just the construction order of the constant list.
- **TC-006 iteration over `_ALL_GUARDRAILS`**: Catches a scenario where a new guardrail is added to the constant tuple but not included in `_DEFAULT_SYSTEM_PROMPT` — the loop checks all entries dynamically.
- **TC-013 tests the constant, not the function**: Provides a compile-time-equivalent check that the module-level constant is correct, independent of any lru_cache or settings patching.
- **`_settings()` helper**: Thin `SimpleNamespace` factory — same pattern as US_019/US_020 tests. `get_settings` patched at `claude_provider.get_settings` (correct module-level binding). No `.env` file or real database needed.
- **TC-010 error message check**: `pytest.raises(ConfigurationError, match="4 required guardrail")` verifies both the exception type and that the error message reports the correct missing count — catching a regression where the count is wrong.
