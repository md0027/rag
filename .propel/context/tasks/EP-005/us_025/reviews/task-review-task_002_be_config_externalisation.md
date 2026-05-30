# Task Review — task_002_be_config_externalisation

## Review Summary

| Dimension | Assessment |
|-----------|------------|
| AC-6 coverage | ✅ All 8 tunable params present with correct defaults |
| Provider config | ✅ All 5 provider fields present |
| Pydantic coercion | ✅ int fields auto-coerce from env strings; bad values → ValidationError |
| Field naming | ✅ snake_case in Python matches SCREAMING_SNAKE_CASE env var convention (pydantic-settings) |
| No regression | ✅ Existing fields unchanged |

## Files Reviewed

| File | Status |
|------|--------|
| `backend/config.py` | ✅ Correct |

## AC Verification

| AC | Requirement | Field in Settings | Default | Status |
|----|-------------|-------------------|---------|--------|
| AC-6 | CHUNK_SIZE | `chunk_size: int` | 512 | ✅ |
| AC-6 | OVERLAP | `overlap: int` | 50 | ✅ |
| AC-6 | TOP_K_TEXT | `top_k_text: int` | 5 | ✅ |
| AC-6 | TOP_K_IMAGES | `top_k_images: int` | 3 | ✅ |
| AC-6 | MODEL_NAME | `model_name: str` | `"claude-haiku-4-5-20251001"` | ✅ |
| AC-6 | MAX_IMAGES | `max_images: int` | 3 | ✅ |
| AC-6 | HNSW_M | `hnsw_m: int` | 16 | ✅ |
| AC-6 | HNSW_EF_CONSTRUCTION | `hnsw_ef_construction: int` | 64 | ✅ |

## Provider Fields

| Field | Default | Purpose |
|-------|---------|---------|
| `active_provider` | `"claude"` | ProviderRegistry lookup key |
| `ollama_base_url` | `"http://localhost:11434"` | OllamaProvider base URL |
| `ollama_model` | `"llama3.2"` | OllamaProvider model tag |
| `gemini_api_key` | `None` | GeminiProvider API key |
| `gemini_model` | `"gemini-1.5-flash"` | GeminiProvider model name |

## Edge Case Verification

| Edge Case | Behaviour | Status |
|-----------|-----------|--------|
| `CHUNK_SIZE=abc` | pydantic raises `ValidationError` at startup (int coercion fails) | ✅ by pydantic |
| `GEMINI_API_KEY` not set | `gemini_api_key=None`; `GeminiProvider.__init__` raises `ValueError` on use | ✅ |
| Env var overrides | All fields use `SettingsConfigDict(case_sensitive=False)`; env vars override defaults | ✅ |

## Notes

- `model_name` and `claude_model` are separate fields: `claude_model` is the Claude-specific identifier (used by ClaudeProvider directly), while `model_name` is the canonical alias used for display and registry routing.
- All new fields are in a distinct section with comment headers for readability.
- `extra="ignore"` ensures unknown env vars don't cause ValidationError.
