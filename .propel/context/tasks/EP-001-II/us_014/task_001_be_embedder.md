# Task — task_001_be_embedder

## Requirement Reference

- User Story: us_014
- Story Location: .propel/context/tasks/EP-001-II/us_014/us_014.md
- Acceptance Criteria:
  - AC-1: `embed_texts(chunks) -> np.ndarray` shape `(N, 384)` float32, via `sentence-transformers` `pritamdeka/S-PubMedBert-MS-MARCO`
  - AC-2: `embed_images(paths) -> np.ndarray` shape `(N, 512)` float32, via `open_clip` `hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224`
  - AC-3: CPU fallback when no CUDA GPU available (and when CUDA OOM)
  - AC-4: Empty list → `(0, 384)` or `(0, 512)` without loading model
  - AC-5: All output vectors L2-normalised (unit norm) for `vector_cosine_ops`
  - AC-6: Singleton/lazy-load — model loaded once per process, peak memory ≤ 4 GB
- Edge Cases:
  - Corrupted PNG → WARNING per path, partial output, no raise
  - Very long text chunk → sentence-transformers truncates silently; still 384-dim
  - CUDA OOM during model load → catch `torch.cuda.OutOfMemoryError`, retry on CPU
  - Model download failure → raises `OSError` (propagated to orchestrator)

## Design References

| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |

## Applicable Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |
| ML | sentence-transformers | 3.3.0 |
| ML | open-clip-torch | 2.24.0 |
| ML | torch | 2.1.2 |
| Numerics | numpy | 1.26.4 |

## Task Overview

Create `backend/embedder.py` exposing:

1. **Module constants**: `_TEXT_MODEL_NAME`, `_IMAGE_MODEL_NAME`, `_TEXT_DIM=384`, `_IMAGE_DIM=512`
2. **Module singletons**: `_text_model`, `_image_model`, `_image_preprocess` (all `None` at import time)
3. **`_get_device() -> str`** — `"cuda"` if `torch.cuda.is_available()` else `"cpu"`
4. **`_get_text_model()`** — lazy-load `SentenceTransformer(_TEXT_MODEL_NAME)`; catch `torch.cuda.OutOfMemoryError` → retry on CPU (AC-6, AC-3 edge)
5. **`_get_image_model()`** — lazy-load via `open_clip.create_model_from_pretrained(_IMAGE_MODEL_NAME)`; same OOM guard (AC-6, AC-3 edge)
6. **`embed_texts(chunks: List[str]) -> np.ndarray`** — empty guard → `(0, 384)`; `model.encode(..., normalize_embeddings=True)` → float32 (AC-1, AC-4, AC-5)
7. **`embed_images(image_paths: List[str]) -> np.ndarray`** — empty guard → `(0, 512)`; per-image try/except with WARNING skip; `torch.no_grad()` batch encode; L2-normalise; float32 (AC-2, AC-4, AC-5, edge)

**Add to `requirements.txt`**:
```
sentence-transformers==3.3.0
open-clip-torch==2.24.0
torch==2.1.2
numpy==1.26.4
```

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/embedder.py` | CREATE | Text + image embedding module |
| `backend/requirements.txt` | UPDATE | Add 4 new dependencies |

## Implementation Checklist

- [ ] Module constants + singleton globals
- [ ] `_get_device()` with torch import guard
- [ ] `_get_text_model()` with lazy load + CUDA OOM fallback
- [ ] `_get_image_model()` with lazy load + CUDA OOM fallback + `.eval()`
- [ ] `embed_texts()` empty guard, encode, float32 cast
- [ ] `embed_images()` empty guard, PIL per-image try/except, torch.stack, normalize, float32 cast
- [ ] requirements.txt updated with 4 new deps
