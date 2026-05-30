# Test Plan — task_001_be_provider_implementation

## Requirement Reference
- User Story: US_025
- Task: task_001_be_provider_implementation
- AC covered: AC-2, AC-3, AC-4, AC-5

## Technology
| Layer | Tool | Version |
|-------|------|---------|
| Test runner | pytest | 8.3.0 |
| Async support | pytest-asyncio | 0.24.0 |
| Mocking | unittest.mock | stdlib |
| HTTP mocking | pytest-httpx (or httpx mock) / unittest.mock.patch | — |

## Test Files
| File | Scope |
|------|-------|
| `backend/tests/test_ollama_provider.py` | `OllamaProvider` — AC-2 + edge cases |
| `backend/tests/test_gemini_provider.py` | `GeminiProvider` — AC-3 + edge cases |
| `backend/tests/test_provider_registry.py` | `ProviderRegistry` — AC-4, AC-5 + edge cases |

## Test Cases

### test_ollama_provider.py

| ID | Name | Description | Type |
|----|------|-------------|------|
| TP-OL-001 | `test_supports_vision_is_false` | `OllamaProvider().supports_vision()` returns `False` | unit |
| TP-OL-002 | `test_generate_returns_response_text` | Mock `httpx.post` returns 200 with `{"message": {"content": "hello"}}` → `generate()` returns `"hello"` | unit |
| TP-OL-003 | `test_generate_strips_trailing_slash_from_base_url` | `OLLAMA_BASE_URL=http://localhost:11434/` → request URL uses no double-slash | unit |
| TP-OL-004 | `test_generate_404_raises_value_error` | Mock 404 response → `ValueError("Ollama model not found: llama3.2")` | unit |
| TP-OL-005 | `test_generate_connect_error_raises_connection_error` | Mock `httpx.ConnectError` → `ConnectionError` with base URL in message | unit |
| TP-OL-006 | `test_generate_non_404_http_error_raises` | Mock 500 response → `httpx.HTTPStatusError` raised by `raise_for_status()` | unit |
| TP-OL-007 | `test_stream_yields_text_then_done` | `stream()` async generator yields `data: <text>` then `data: [DONE]` | unit (async) |
| TP-OL-008 | `test_generate_builds_system_message_first` | Assert first element of POSTed `messages` has `role="system"` | unit |
| TP-OL-009 | `test_generate_with_list_content_extracts_text` | Message with list-of-blocks content → text extracted correctly | unit |

### test_gemini_provider.py

| ID | Name | Description | Type |
|----|------|-------------|------|
| TP-GM-001 | `test_missing_api_key_raises_value_error` | `GEMINI_API_KEY` not set → `ValueError("GEMINI_API_KEY not configured")` at init | unit |
| TP-GM-002 | `test_supports_vision_is_true` | With valid key, `GeminiProvider().supports_vision()` returns `True` | unit |
| TP-GM-003 | `test_generate_returns_model_text` | Mock `genai.GenerativeModel.generate_content` → `generate()` returns `.text` | unit |
| TP-GM-004 | `test_generate_passes_system_as_first_part` | Prompt string starts with `[SYSTEM]\n<system>` | unit |
| TP-GM-005 | `test_generate_includes_user_message` | User message appears in prompt under `[USER]` tag | unit |
| TP-GM-006 | `test_stream_yields_text_then_done` | `stream()` yields SSE data then `[DONE]` | unit (async) |
| TP-GM-007 | `test_missing_package_raises_import_error` | Mock `builtins.__import__` to simulate missing package → `ImportError` with pip hint | unit |

### test_provider_registry.py

| ID | Name | Description | Type |
|----|------|-------------|------|
| TP-PR-001 | `test_get_provider_claude_returns_claude_instance` | `registry.get_provider("claude")` returns `ClaudeProvider` (with mocked settings) | unit |
| TP-PR-002 | `test_get_provider_ollama_returns_ollama_instance` | `registry.get_provider("ollama")` returns `OllamaProvider` | unit |
| TP-PR-003 | `test_get_provider_gemini_returns_gemini_instance` | `registry.get_provider("gemini")` returns `GeminiProvider` (with mocked key) | unit |
| TP-PR-004 | `test_unknown_provider_raises_value_error` | `registry.get_provider("unknown")` → `ValueError("Unknown provider: unknown")` | unit |
| TP-PR-005 | `test_register_custom_provider_reachable` | Register custom provider class → `get_provider(name)` returns instance | unit |
| TP-PR-006 | `test_register_non_provider_raises_type_error` | `registry.register("x", object)` → `TypeError` | unit |
| TP-PR-007 | `test_registered_names_sorted` | `registered_names` returns sorted list | unit |
| TP-PR-008 | `test_fresh_instance_has_three_providers` | New `ProviderRegistry()` always has exactly `{"claude","ollama","gemini"}` | unit |

## Coverage Targets

| Module | Min Coverage |
|--------|-------------|
| `ollama_provider.py` | 85% |
| `gemini_provider.py` | 85% |
| `provider_registry.py` | 90% |

## Fixtures Required

- `mock_settings` — patch `config.get_settings()` to return a Settings-like object with safe test values (no real API keys needed)
- `mock_httpx_post` — `unittest.mock.patch("ollama_provider.httpx.post")`
- `mock_genai` — `unittest.mock.patch("gemini_provider.google.generativeai")`
