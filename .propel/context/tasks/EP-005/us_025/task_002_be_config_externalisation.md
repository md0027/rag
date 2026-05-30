# Task - task_002_be_config_externalisation

## Requirement Reference
- User Story: US_025
- Story Location: .propel/context/tasks/EP-005/us_025/us_025.md
- Acceptance Criteria:
    - AC-6: `settings` exposes `CHUNK_SIZE=512`, `OVERLAP=50`, `TOP_K_TEXT=5`, `TOP_K_IMAGES=3`, `MODEL_NAME="claude-haiku-4-5-20251001"`, `MAX_IMAGES=3`, `HNSW_M=16`, `HNSW_EF_CONSTRUCTION=64`; each overridable via env var; int fields coerced from env strings
- Edge Cases:
    - `CHUNK_SIZE=abc` → `ValidationError` at startup (pydantic type coercion)
    - Provider-specific keys (`OLLAMA_BASE_URL`, `GEMINI_API_KEY`, `ACTIVE_PROVIDER`) also externalised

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
| Backend | pydantic-settings | 2.5.2 |

## Task Overview

Extend `Settings` in `config.py` with the eight AC-6 tunable parameters and the provider-specific config fields required by `OllamaProvider` and `GeminiProvider`.

## Dependent Tasks

None.

## Impacted Components

- **MODIFY** `backend/config.py` — add 8 RAG tunable params + 5 provider params

## Implementation Plan

1. Add `chunk_size`, `overlap`, `top_k_text`, `top_k_images`, `model_name`, `max_images`, `hnsw_m`, `hnsw_ef_construction` int/str fields with their AC-6 defaults to `Settings`
2. Add `ollama_base_url`, `ollama_model`, `gemini_api_key`, `gemini_model`, `active_provider` fields

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | `backend/config.py` | Add 13 new fields to Settings |

## Implementation Checklist

- [ ] Add `chunk_size: int = Field(default=512, ...)`
- [ ] Add `overlap: int = Field(default=50, ...)`
- [ ] Add `top_k_text: int = Field(default=5, ...)` and `top_k_images: int = Field(default=3, ...)`
- [ ] Add `model_name: str`, `max_images: int`, `hnsw_m: int`, `hnsw_ef_construction: int`
- [ ] Add `ollama_base_url`, `ollama_model`, `gemini_api_key`, `gemini_model`, `active_provider`
