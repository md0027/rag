# Task - task_001_be_provider_implementation

## Requirement Reference
- User Story: US_025
- Story Location: .propel/context/tasks/EP-005/us_025/us_025.md
- Acceptance Criteria:
    - AC-1: `BaseProvider` is abstract; direct instantiation raises `TypeError`; conforming subclasses satisfy `isinstance(..., BaseProvider)`
    - AC-2: `OllamaProvider.generate()` calls `POST /api/chat`; returns response text; `supports_vision()` returns `False`; unreachable → `ConnectionError`; model 404 → `ValueError`
    - AC-3: `GeminiProvider.generate()` calls Google Gemini SDK; `supports_vision()` returns `True`; missing key → `ValueError("GEMINI_API_KEY not configured")`
    - AC-4: `ProviderRegistry` pre-populated with `{"claude", "ollama", "gemini"}`; unknown name → `ValueError`; `get_provider(name)` returns new instance
    - AC-5: `register()` + `get_provider()` support runtime extensibility without touching any other file
- Edge Cases:
    - Unknown provider → `ValueError("Unknown provider: {name}")`
    - Ollama 404 → `ValueError("Ollama model not found: {model_name}")`
    - `GEMINI_API_KEY` empty → `ValueError("GEMINI_API_KEY not configured")`
    - Thread-safe `register()` and `get_provider()` via `threading.Lock`
    - `ClaudeProvider` backward compatibility: no signature changes to `BaseProvider`

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |
| **Wireframe Status** | N/A |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | N/A |
| **Screen Spec** | N/A |
| **UXR Requirements** | N/A |
| **Design Tokens** | N/A |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python / FastAPI | 3.11 / 0.115.0 |
| AI/ML (Ollama) | httpx (existing dep) | 0.27.0 |
| AI/ML (Gemini) | google-generativeai | latest |
| Pattern | Strategy Pattern | N/A |

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | Yes |
| **AIR Requirements** | FR-032 (provider switching), NFR-013 (single-file extensibility) |
| **AI Pattern** | N/A (Provider Abstraction / Strategy) |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | Ollama (local), Google Gemini |

## Task Overview

Create `ollama_provider.py`, `gemini_provider.py`, and `provider_registry.py`. Add `google-generativeai` to `requirements.txt`. The existing `base_provider.py` already satisfies AC-1 with its three abstract methods — no changes needed. Ollama calls use `httpx` (already a dep); Gemini uses `google.generativeai`.

## Dependent Tasks

task_002_be_config_externalisation (same US, parallel) — `OllamaProvider` and `GeminiProvider` read `ollama_base_url`, `ollama_model`, `gemini_api_key`, `gemini_model` from `get_settings()`.

## Impacted Components

- **NEW** `backend/ollama_provider.py`
- **NEW** `backend/gemini_provider.py`
- **NEW** `backend/provider_registry.py`
- **MODIFY** `backend/requirements.txt` — add `google-generativeai`

## Implementation Plan

1. **`ollama_provider.py`**: `OllamaProvider(BaseProvider)` — `__init__` reads `settings.ollama_base_url` + `settings.ollama_model`; `generate()` sends `httpx.post` with `stream=False` JSON body; maps `ConnectError → ConnectionError`; maps `404 → ValueError`; `stream()` is a non-streaming SSE wrapper over `generate()`; `supports_vision()` returns `False`
2. **`gemini_provider.py`**: `GeminiProvider(BaseProvider)` — `__init__` validates `settings.gemini_api_key` (raises `ValueError` if falsy); calls `google.generativeai.configure()`; `generate()` converts messages to a single prompt string and calls `model.generate_content()`; `stream()` is a non-streaming SSE wrapper; `supports_vision()` returns `True`
3. **`provider_registry.py`**: `ProviderRegistry` with `threading.Lock`, `_registry: dict[str, type]`, `register(name, cls)`, `get_provider(name) → BaseProvider`; module-level `registry = ProviderRegistry()` singleton
4. **`requirements.txt`**: add `google-generativeai>=0.8.0`

## Current Project State

```
backend/
  base_provider.py       (existing — no changes)
  claude_provider.py
  ollama_provider.py     ← NEW
  gemini_provider.py     ← NEW
  provider_registry.py   ← NEW
  requirements.txt       ← MODIFY
```

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/ollama_provider.py` | Ollama REST API provider |
| CREATE | `backend/gemini_provider.py` | Google Gemini SDK provider |
| CREATE | `backend/provider_registry.py` | Thread-safe provider registry singleton |
| MODIFY | `backend/requirements.txt` | Add google-generativeai |

## Implementation Checklist

- [ ] Create `ollama_provider.py` with `OllamaProvider(BaseProvider)` — `generate()`, `stream()`, `supports_vision()`
- [ ] Map `httpx.ConnectError` → `ConnectionError`; Ollama 404 → `ValueError("Ollama model not found: {model}")`
- [ ] Create `gemini_provider.py` with `GeminiProvider(BaseProvider)` — validate API key in `__init__`
- [ ] Implement `GeminiProvider.generate()` converting message list to Gemini prompt
- [ ] Create `provider_registry.py` with `ProviderRegistry` class, `threading.Lock`, `register()`, `get_provider()`
- [ ] Pre-populate registry with `{"claude": ClaudeProvider, "ollama": OllamaProvider, "gemini": GeminiProvider}`
- [ ] Add `google-generativeai>=0.8.0` to `requirements.txt`
- [ ] Verify `isinstance(OllamaProvider(...), BaseProvider)` and `isinstance(GeminiProvider(...), BaseProvider)` hold
