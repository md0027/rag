# Test Plan - test_plan_be_biomedical_model_guard

## Requirement Reference
- **User Story**: us_039
- **Story Location**: .propel/context/tasks/EP-009/us_039/us_039.md
- **Layer**: BE
- **Related Test Plans**: N/A
- **Acceptance Criteria Covered**:
  - AC-1: Text model validated against `_ALLOWED_TEXT_MODELS` frozenset; `ValueError` raised for unknown names
  - AC-2: Image model validated against `_ALLOWED_IMAGE_MODELS` frozenset; `ValueError` raised for unknown names
  - AC-3: Generic model name (`all-MiniLM-L6-v2`) via env var raises `ValueError`
  - AC-4: Radiology section headers (`IMPRESSION:`, `FINDINGS:`, etc.) preserved verbatim in chunk text; `_detect_section` uses precise `\s*:` regex
  - AC-5: Medical terminology passes through character-for-character identical in chunk output
  - AC-6: frozenset is hardcoded; env var can supply name but cannot bypass validation

## Test Plan Overview

Unit tests for US_039 biomedical model guard and radiology terminology preservation:
1. `_validate_text_model()` — allow-list enforcement, whitespace trimming, error message format
2. `_validate_image_model()` — same for image model
3. `_get_text_model()` — reads `TEXT_EMBEDDING_MODEL` env var; validated before load
4. `_get_image_model()` — reads `IMAGE_EMBEDDING_MODEL` env var; validated before load
5. `_detect_section()` — updated regex requires colon; "impression" (no colon) no longer matches
6. `chunk_text()` — section headers appear verbatim; medical terms pass through unchanged

## Dependent Tasks
- task_001_embedder_model_allowlist.md (must be implemented first)
- task_002_chunker_section_header_precision.md (must be implemented first)

## Components Under Test

| Component | Type | File Path | Responsibilities |
|-----------|------|-----------|------------------|
| `_validate_text_model` | function | backend/embedder.py | Strips + checks text model against frozenset |
| `_validate_image_model` | function | backend/embedder.py | Strips + checks image model against frozenset |
| `_ALLOWED_TEXT_MODELS` | frozenset | backend/embedder.py | Authoritative allow-list for text models |
| `_ALLOWED_IMAGE_MODELS` | frozenset | backend/embedder.py | Authoritative allow-list for image models |
| `_get_text_model` | function | backend/embedder.py | Reads env var + validates before loading |
| `_get_image_model` | function | backend/embedder.py | Reads env var + validates before loading |
| `_detect_section` | function | backend/chunker.py | Detects section headers requiring colon |
| `chunk_text` | function | backend/chunker.py | Preserves verbatim text pass-through |

## Test Cases

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-001 | positive | `_validate_text_model` accepts valid biomedical name | Name = `"pritamdeka/S-PubMedBert-MS-MARCO"` | `_validate_text_model(name)` | Returns stripped name | `result == "pritamdeka/S-PubMedBert-MS-MARCO"` |
| TC-002 | negative | `_validate_text_model` rejects generic model | Name = `"all-MiniLM-L6-v2"` | `_validate_text_model(name)` | `ValueError` raised | Message contains `"Invalid text embedding model 'all-MiniLM-L6-v2'"` and `"biomedical-tuned"` |
| TC-003 | negative | `_validate_text_model` rejects empty string | Name = `""` | `_validate_text_model(name)` | `ValueError` raised | `"Invalid text embedding model ''"` |
| TC-004 | edge_case | `_validate_text_model` strips whitespace before lookup | Name = `"  pritamdeka/S-PubMedBert-MS-MARCO  "` | `_validate_text_model(name)` | Returns stripped name (no ValueError) | `result == "pritamdeka/S-PubMedBert-MS-MARCO"` |
| TC-005 | edge_case | `_validate_text_model` whitespace-padded generic rejected | Name = `" all-MiniLM-L6-v2 "` | `_validate_text_model(name)` | `ValueError` raised | `"Invalid text embedding model 'all-MiniLM-L6-v2'"` (stripped name in message) |
| TC-006 | positive | `_validate_image_model` accepts BiomedCLIP | Name = `"hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224"` | `_validate_image_model(name)` | Returns stripped name | No exception |
| TC-007 | negative | `_validate_image_model` rejects generic CLIP | Name = `"openai/clip-vit-base-patch32"` | `_validate_image_model(name)` | `ValueError` raised | Message contains `"Only BiomedCLIP is permitted"` |
| TC-008 | positive | `_ALLOWED_TEXT_MODELS` is a frozenset | Access `_ALLOWED_TEXT_MODELS` | Type check | `isinstance(frozenset)` | True; cannot be extended at runtime |
| TC-009 | positive | `_ALLOWED_IMAGE_MODELS` is a frozenset | Access `_ALLOWED_IMAGE_MODELS` | Type check | `isinstance(frozenset)` | True |
| TC-010 | positive | `_get_text_model` uses env var when set to valid value | `TEXT_EMBEDDING_MODEL` env var = valid model | `embed_texts(["text"])` called | Model loaded with valid name | `_st_constructor_calls == 1` and no `ValueError` |
| TC-011 | negative | `_get_text_model` raises ValueError for invalid env var | `TEXT_EMBEDDING_MODEL=all-MiniLM-L6-v2` in env | `embed_texts(["text"])` called | `ValueError` raised before `SentenceTransformer()` | `_st_constructor_calls == 0` |
| TC-012 | negative | `_get_image_model` raises ValueError for invalid env var | `IMAGE_EMBEDDING_MODEL=openai/clip-vit-base-patch32` in env | `embed_images(["x.png"])` called | `ValueError` raised before `create_model_from_pretrained()` | `_clip_loader_calls == 0` |
| TC-013 | positive | `_detect_section` matches `IMPRESSION:` | Text = `"IMPRESSION: lung fields clear"` | `_detect_section(text)` | Returns `"IMPRESSION"` | `result == "IMPRESSION"` |
| TC-014 | positive | `_detect_section` matches mid-paragraph header | Text = `"The FINDINGS: show consolidation"` | `_detect_section(text)` | Returns `"FINDINGS"` | `result == "FINDINGS"` |
| TC-015 | negative | `_detect_section` no longer matches header without colon | Text = `"The overall impression was positive"` | `_detect_section(text)` | Returns `None` | `result is None` |
| TC-016 | positive | `chunk_text` preserves `IMPRESSION:` verbatim | Text with `"IMPRESSION:"` in input | `chunk_text(text)` | Output chunks contain `"IMPRESSION:"` unchanged | Any chunk `.text` contains substring `"IMPRESSION:"` |
| TC-017 | positive | `chunk_text` preserves medical terms unchanged | Text with `"CT angiography"`, `"T2-weighted MRI"`, `"SUV 3.2"` | `chunk_text(text)` | Joined output contains each term exactly | All terms present character-for-character |
| TC-018 | positive | `chunk_text` preserves non-ASCII Greek letters | Text with `"α-fetoprotein"` | `chunk_text(text)` | Output contains `"α-fetoprotein"` | Substring present in joined chunk text |
| EC-001 | edge_case | `_detect_section` matches `FINDINGS :` (space before colon) | Text = `"FINDINGS : consolidation"` | `_detect_section(text)` | Returns `"FINDINGS"` | `result == "FINDINGS"` (per `\s*:` regex) |

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | backend/tests/test_biomedical_model_guard.py | New test file covering US_039 AC-1/2/3/4/5/6 |

## Mocking Strategy

| Dependency | Mock Type | Mock Behavior | Return Value |
|------------|-----------|---------------|--------------|
| `sentence_transformers.SentenceTransformer` | `sys.modules` pre-population | Counted mock constructor | tracks call count |
| `open_clip.create_model_from_pretrained` | `sys.modules` pre-population | Counted mock function | tracks call count |
| `os.environ["TEXT_EMBEDDING_MODEL"]` | `monkeypatch.setenv/delenv` | Control model name override | String |
| `os.environ["IMAGE_EMBEDDING_MODEL"]` | `monkeypatch.setenv/delenv` | Control model name override | String |
| `embedder._text_model` | direct assignment | Reset singleton | `None` |
| `embedder._image_model` | direct assignment | Reset singleton | `None` |

## Test Data

| Scenario | Input | Expected Output |
|----------|-------|-----------------|
| Valid text model | `"pritamdeka/S-PubMedBert-MS-MARCO"` | Same string (no exception) |
| Generic text model | `"all-MiniLM-L6-v2"` | `ValueError` |
| Valid image model | `"hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224"` | Same string |
| Generic CLIP model | `"openai/clip-vit-base-patch32"` | `ValueError` |
| Section with colon | `"IMPRESSION: clear"` | `"IMPRESSION"` |
| Section without colon | `"The impression is"` | `None` |
| Medical radiology text | `"CT angiography T2-weighted MRI SUV 3.2 FDG-PET/CT GFR <60 mL/min/1.73m²"` | Verbatim in chunk |

## Test Commands
- **Run Tests**: `cd backend && python -m pytest tests/test_biomedical_model_guard.py -v`
- **Run with Coverage**: `cd backend && python -m pytest tests/test_biomedical_model_guard.py --cov=embedder --cov=chunker --cov-report=term-missing`

## Coverage Target
- **Line Coverage**: 100% for `_validate_text_model`, `_validate_image_model`
- **Branch Coverage**: 100% for both validation functions
- **Critical Paths**: validation rejection branch, whitespace strip + reject, env var override path

## Documentation References
- **Framework Docs**: https://docs.pytest.org/
- **Project Test Patterns**: backend/tests/test_embedder.py, backend/tests/test_chunker.py

## Implementation Checklist
- [ ] Create `backend/tests/test_biomedical_model_guard.py`
- [ ] Implement TC-001 through TC-018 and EC-001
- [ ] Run test suite and confirm all pass
- [ ] Confirm existing `test_embedder.py` and `test_chunker.py` still pass
