# Task — task_001_be_chunker

## Requirement Reference

- User Story: us_013
- Story Location: .propel/context/tasks/EP-001-I/us_013/us_013.md
- Acceptance Criteria:
  - AC-1: Chunks of at most 512 tokens, measured by injected tokenizer (default: word-split approximation; production: BioMedBERT tokenizer via `tokenize_fn`)
  - AC-2: Last 50 tokens of chunk N == first 50 tokens of chunk N+1 (sliding window overlap)
  - AC-3: Split prefers radiology section headers (FINDINGS, IMPRESSION, TECHNIQUE, HISTORY, CONCLUSION) within the boundary search window over mid-sentence splits
  - AC-4: Sentence boundary fallback when no section header is detected in the search window
  - AC-5: Text shorter than max_tokens → single chunk, no padding
  - AC-6: Each `ChunkRecord` carries `chunk_index` (0-based), `token_count`, `section` (uppercase or None)
- Edge Cases:
  - Dense sentence > 512 tokens → hard split at boundary, WARNING logged
  - Empty / whitespace-only input → returns `[]`
  - Mixed-case section headers ("Findings:", "findings") → case-insensitive match; section uppercased
  - Unicode / clinical abbreviations → word-split handles them as-is; no character-level split

## Design References

| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |

## Applicable Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |
| Libraries | re, logging, dataclasses | stdlib |

## Task Overview

Create `backend/chunker.py` exposing:

1. `ChunkRecord` dataclass: `chunk_index: int`, `text: str`, `token_count: int`, `section: Optional[str]`
2. Module constants: `_MAX_TOKENS=512`, `_OVERLAP_TOKENS=50`, `_BOUNDARY_SEARCH_WINDOW=50`
3. `_SECTION_HEADERS` frozenset + `_SECTION_PATTERN` compiled regex (case-insensitive)
4. `_default_tokenize(text)` — whitespace word-split
5. `_detect_section(text)` — first section header in text or None
6. `_find_sentence_ends(tokens)` — set of indices of tokens ending with `.!?`
7. `_find_section_starts(tokens)` — set of indices of section header tokens (strip trailing punctuation)
8. `chunk_text(text, max_tokens=512, overlap_tokens=50, tokenize_fn=None) -> List[ChunkRecord]`

**Algorithm**: Token-level sliding window with boundary-aware split point adjustment:
- `start = 0`, advance by `end - overlap_tokens` each iteration
- At each `end`, search backward `_BOUNDARY_SEARCH_WINDOW` tokens for section header (preferred) or sentence ending (fallback)
- Stop when remaining content after overlap is ≤ `overlap_tokens`
- Raises WARNING when hard split (no boundary found)

No `requirements.txt` changes needed.

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/chunker.py` | CREATE | Text chunker module |

## Implementation Checklist

- [ ] Define `ChunkRecord` dataclass
- [ ] Define module constants and compiled regex
- [ ] Implement `_default_tokenize`, `_detect_section`
- [ ] Implement `_find_sentence_ends`, `_find_section_starts` (strip trailing punctuation)
- [ ] Implement `chunk_text` — guard for empty, short, and long text
- [ ] Sliding window with boundary search (section header → sentence end → hard split)
- [ ] Stop condition: `n - next_start <= overlap_tokens`
