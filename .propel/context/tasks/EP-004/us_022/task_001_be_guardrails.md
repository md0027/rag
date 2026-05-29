# Task: task_001_be_guardrails

## Summary

Extend `build_system_prompt()` in `backend/claude_provider.py` with four explicit safety
guardrail clauses, add custom-prompt override validation, and update `config.py`
with the `CUSTOM_SYSTEM_PROMPT` env variable (US_022, EP-004).

## UI Impact

No

## Public API

| Symbol | Module | AC |
|--------|--------|----|
| `ConfigurationError` (exception class) | `claude_provider.py` | edge case |
| `_GUARDRAIL_NO_DIAGNOSIS` constant | `claude_provider.py` | AC-2 |
| `_GUARDRAIL_CONTEXT_ONLY` constant | `claude_provider.py` | AC-1 |
| `_GUARDRAIL_NO_HALLUCINATION` constant | `claude_provider.py` | AC-3 |
| `_GUARDRAIL_CITE_ALL` constant | `claude_provider.py` | AC-4 |
| `build_system_prompt() -> str` (updated) | `claude_provider.py` | AC-1–AC-5 |
| `Settings.custom_system_prompt` | `config.py` | edge case |

## Design

### New constants (guardrail clauses)

```
_GUARDRAIL_NO_DIAGNOSIS  — AC-2 literal
_GUARDRAIL_CONTEXT_ONLY  — AC-1 literal
_GUARDRAIL_NO_HALLUCINATION — AC-3 literal
_GUARDRAIL_CITE_ALL      — AC-4 literal
```

`_CITATION_INSTRUCTION` (from US_020) is **removed** and superseded by `_GUARDRAIL_CITE_ALL`.

### Prompt assembly order (edge case: no-diagnosis before context-only)

```
_PERSONA
  ↓
_GUARDRAIL_NO_DIAGNOSIS   ← must come before context-only
  ↓
_GUARDRAIL_CONTEXT_ONLY
  ↓
_GUARDRAIL_NO_HALLUCINATION
  ↓
_GUARDRAIL_CITE_ALL
```

All sections joined with `"\n\n"`.

### Custom prompt override validation

```python
settings = get_settings()
if settings.custom_system_prompt:
    missing = [c for c in _ALL_GUARDRAILS if c not in custom]
    if missing:
        raise ConfigurationError(...)
    return custom
```

`_ALL_GUARDRAILS` tuple = `(_GUARDRAIL_NO_DIAGNOSIS, _GUARDRAIL_CONTEXT_ONLY, _GUARDRAIL_NO_HALLUCINATION, _GUARDRAIL_CITE_ALL)`.

### `config.py` change

Add:
```python
custom_system_prompt: Optional[str] = Field(
    default=None,
    description="Override the default system prompt. Must contain all four guardrail clauses.",
)
```

### Breaking change to existing test

`test_session_memory.py` TC-001 asserts the old `_CITATION_INSTRUCTION` literal.  
→ Update assertion to check `_GUARDRAIL_CITE_ALL` literal instead.

## Implementation Checklist

- [ ] Remove `_CITATION_INSTRUCTION` constant from `claude_provider.py`
- [ ] Add `ConfigurationError`, `_GUARDRAIL_*` constants, `_ALL_GUARDRAILS` tuple
- [ ] Update `build_system_prompt()` with ordered guardrail assembly + custom override
- [ ] Add `custom_system_prompt: Optional[str]` to `Settings` in `config.py`
- [ ] Update TC-001 assertion in `test_session_memory.py`

## Traceability

| Field | Value |
|-------|-------|
| Story | US_022 |
| Epic  | EP-004 |
| ACs covered | AC-1, AC-2, AC-3, AC-4, AC-5 (AC-6 via test file) |
| Requirement tags | AIR-Q01, AIR-Q03, AIR-S01, AIR-S02 |
