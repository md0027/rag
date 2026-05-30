# Task - task_001_embedder_model_allowlist

## Requirement Reference
- User Story: us_039
- Story Location: .propel/context/tasks/EP-009/us_039/us_039.md
- Acceptance Criteria:
    - AC-1: Text embedding model validated against `frozenset({"pritamdeka/S-PubMedBert-MS-MARCO"})` at startup; `ValueError` raised for unknown models
    - AC-2: Image embedding model validated against `frozenset({"hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224"})` at startup; `ValueError` raised for unknown models
    - AC-3: Generic model name (e.g., `all-MiniLM-L6-v2`) set via env var raises `ValueError`; app does not proceed to load model
    - AC-6: Allow-list is a hardcoded `frozenset` in `embedder.py`; env var override is validated against it; no env var can bypass the list
- Edge Case:
    - Model name with leading/trailing whitespace: `.strip()`ped before allow-list lookup
    - Embedder model download failure: `OSError` propagated; error written to ingestion error log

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
| Backend | Python | 3.11 |
| Framework | FastAPI | 0.115.x |
| Library | sentence-transformers | 3.x |
| Library | open_clip_torch | 2.x |
| Library | pydantic-settings | 2.x |

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | No |
| **AIR Requirements** | N/A |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | N/A |

## Mobile References (Mobile Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **Mobile Impact** | No |
| **Platform Target** | N/A |
| **Min OS Version** | N/A |
| **Mobile Framework** | N/A |

## Task Overview

Add two `frozenset` allow-list constants and two validation helper functions to `embedder.py`. The model names are read from `config.py` (new fields `text_embedding_model` and `image_embedding_model`) and validated against the hardcoded frozensets before the models are lazy-loaded. This prevents inadvertent substitution of generic non-biomedical models (OWASP A05 — Security Misconfiguration). Also add `text_embedding_model` and `image_embedding_model` fields to `config.py` with the correct biomedical defaults.

## Dependent Tasks
- None

## Impacted Components
- `backend/config.py` — add `text_embedding_model` and `image_embedding_model` fields
- `backend/embedder.py` — add `_ALLOWED_TEXT_MODELS`, `_ALLOWED_IMAGE_MODELS`, `_validate_text_model()`, `_validate_image_model()`; update `_get_text_model()` and `_get_image_model()` to read from config and validate

## Implementation Plan
1. **`config.py`**: Add two new optional fields with correct biomedical defaults:
   ```python
   text_embedding_model: str = Field(
       default="pritamdeka/S-PubMedBert-MS-MARCO",
       description="Text embedding model name. Must be in the biomedical allow-list (embedder.py).",
   )
   image_embedding_model: str = Field(
       default="hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224",
       description="Image embedding model name. Must be BiomedCLIP (embedder.py).",
   )
   ```
2. **`embedder.py`**: Add allow-list constants after the existing `_TEXT_DIM`/`_IMAGE_DIM` constants:
   ```python
   _ALLOWED_TEXT_MODELS: frozenset = frozenset({"pritamdeka/S-PubMedBert-MS-MARCO"})
   _ALLOWED_IMAGE_MODELS: frozenset = frozenset(
       {"hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224"}
   )
   ```
3. **`embedder.py`**: Add two validation functions:
   ```python
   def _validate_text_model(name: str) -> str:
       name = name.strip()
       if name not in _ALLOWED_TEXT_MODELS:
           raise ValueError(
               f"Invalid text embedding model '{name}'. "
               "Only biomedical-tuned models are permitted. See config.py."
           )
       return name

   def _validate_image_model(name: str) -> str:
       name = name.strip()
       if name not in _ALLOWED_IMAGE_MODELS:
           raise ValueError(
               f"Invalid image embedding model '{name}'. "
               "Only BiomedCLIP is permitted."
           )
       return name
   ```
4. **`embedder.py`**: Update `_get_text_model()` to:
   - Import `get_settings` from config
   - Get model name via `get_settings().text_embedding_model`
   - Validate via `_validate_text_model()`
   - Pass validated name to `SentenceTransformer()`
5. **`embedder.py`**: Update `_get_image_model()` similarly with `_validate_image_model()`.

## Current Project State
```
backend/
├── config.py           ← MODIFY: add text_embedding_model, image_embedding_model
├── embedder.py         ← MODIFY: add allow-lists, validators, update lazy-loaders
└── tests/
    └── test_embedder.py
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | backend/config.py | Add `text_embedding_model` and `image_embedding_model` fields |
| MODIFY | backend/embedder.py | Add frozenset allow-lists, validation functions, update `_get_text_model`/`_get_image_model` |

## External References
- OWASP A05 — Security Misconfiguration: https://owasp.org/Top10/A05_2021-Security_Misconfiguration/
- pritamdeka/S-PubMedBert-MS-MARCO: https://huggingface.co/pritamdeka/S-PubMedBert-MS-MARCO
- BiomedCLIP: https://huggingface.co/microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224

## Build Commands
- `cd backend && python -m pytest tests/test_embedder.py -v`

## Implementation Validation Strategy
- [ ] Unit tests pass
- [ ] `ValueError` raised for non-allowlisted model names
- [ ] `.strip()` on model name tested (whitespace bypass edge case)
- [ ] Valid model names accepted without error

## Implementation Checklist
- [ ] Add `text_embedding_model` field to `config.py`
- [ ] Add `image_embedding_model` field to `config.py`
- [ ] Add `_ALLOWED_TEXT_MODELS` frozenset to `embedder.py`
- [ ] Add `_ALLOWED_IMAGE_MODELS` frozenset to `embedder.py`
- [ ] Add `_validate_text_model()` function to `embedder.py`
- [ ] Add `_validate_image_model()` function to `embedder.py`
- [ ] Update `_get_text_model()` to use config + validation
- [ ] Update `_get_image_model()` to use config + validation
