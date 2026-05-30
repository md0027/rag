# Task 002 — Add BiomedCLIP Text Embedding for Image Retrieval

**Story**: US_034 — POST /chat SSE Streaming Endpoint
**File**: `backend/embedder.py`
**Priority**: Must-do (blocks AC-5 — image retrieval with text query)

## What to add

Add `embed_text_for_image_search(text: str) -> np.ndarray` using the BiomedCLIP text encoder.

- BiomedCLIP is a CLIP-based model; text and image embeddings share a 512-dim space
- Uses `model.encode_text(tokenizer([text]))` via open_clip
- Returns a 512-dim float32 unit-norm vector matching `image_retriever.search_images()` input
- Lazy-loads BiomedCLIP model (same singleton as `embed_images`)

## Why needed
- `embed_texts()` returns 384-dim BioMedBERT; incompatible with 512-dim image vector tables
- Cross-modal retrieval (text query → image results) requires CLIP text encoding
- `fusion.search(modality="images"/"both")` requires `image_query_vec` with shape `(512,)`

## Acceptance Criteria
- AC-5: Image retrieval receives correct 512-dim vector from text query
