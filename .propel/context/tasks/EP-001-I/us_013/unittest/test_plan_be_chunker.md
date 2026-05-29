# Test Plan — test_plan_be_chunker

## Module Under Test

`backend/chunker.py`

## Scope

Unit tests for `chunk_text`, `ChunkRecord`, `_detect_section`,
`_find_sentence_ends`, and `_find_section_starts`.  All tests use the default
word-split tokenizer unless injecting a custom `tokenize_fn` (TC-013).

---

## Helper Functions

```python
def _make_words(count: int, prefix: str = "word") -> str:
    """Return a string of `count` space-separated words (no sentence punctuation)."""
    return " ".join(f"{prefix}{i}" for i in range(count))

def _make_sentences(num_sentences: int, words_per_sentence: int = 9) -> str:
    """Return text of `num_sentences` sentences, each `words_per_sentence + 1` tokens.

    Each sentence ends with 'end.' so tokens[9, 19, 29, ...] are sentence-ending tokens.
    """
    sentences = [
        " ".join([f"w{i}_{j}" for j in range(words_per_sentence)]) + " end."
        for i in range(num_sentences)
    ]
    return " ".join(sentences)
```

---

## Test Cases

| ID | Function | Description | Expected |
|----|----------|-------------|----------|
| TC-001 | `ChunkRecord` | Dataclass fields exist and are assignable | `chunk_index`, `text`, `token_count`, `section` all set correctly |
| TC-002 | `chunk_text` | Empty string returns `[]` | `== []` |
| TC-003 | `chunk_text` | Whitespace-only string returns `[]` | `== []` |
| TC-004 | `chunk_text` | Text ≤ max_tokens returns one chunk | `len == 1`, `chunk.text == text.strip()` |
| TC-005 | `chunk_text` | Single chunk metadata correct | `chunk_index=0`, `token_count == len(tokens)`, `section is None` |
| TC-006 | `chunk_text` | Long text produces multiple chunks | `len >= 2` |
| TC-007 | `chunk_text` | 50-token overlap: last N of chunk[k] == first N of chunk[k+1] | Token lists match exactly |
| TC-008 | `chunk_text` | Section header detected in `chunk.section` | `chunk.section == "FINDINGS"` |
| TC-009 | `chunk_text` | Section header preferred over sentence boundary for split | chunk preceding section boundary ends just before header |
| TC-010 | `chunk_text` | Sentence boundary used as fallback split | chunk ends at sentence boundary token |
| TC-011 | `chunk_text` | Hard split: WARNING logged when no boundary found | `logging.WARNING` record emitted; chunk count ≥ 2 |
| TC-012 | `chunk_text` | Case-insensitive section header: "findings" → `section="FINDINGS"` | uppercase canonical name |
| TC-013 | `chunk_text` | Custom `tokenize_fn` is accepted and applied | `chunk.token_count` matches custom tokenizer's output length |
| TC-014 | `chunk_text` | `chunk_index` values are sequential 0-based integers | `[c.chunk_index for c in chunks] == list(range(len(chunks)))` |

---

## Scenarios

### TC-007 Overlap Verification
Create 200-token text using `_make_sentences(20, 9)` (20 × 10 tokens = 200).
Call `chunk_text(text, max_tokens=50, overlap_tokens=10)`.
For each consecutive pair, assert `chunk[k].text.split()[-10:] == chunk[k+1].text.split()[:10]`.

### TC-009 Section Boundary Split
Build text: `_make_words(495) + " FINDINGS " + _make_words(100)`.  With `max_tokens=512`
and `_BOUNDARY_SEARCH_WINDOW=50`, "FINDINGS" at token index 495 falls in the search
window `[462, 511]` → split point set to 495 → chunk 0 ends just before "FINDINGS".

### TC-010 Sentence Boundary Split
Build text: `_make_sentences(55, 9)` (55 × 10 = 550 tokens, sentence ends at indices
9, 19, …).  With default `max_tokens=512`, the search finds a sentence end near token
511 → chunk ends at a sentence boundary.

### TC-011 Hard Split Warning
Build text with `_make_words(600)` (no `.!?` and no section headers) → no boundary
found → WARNING emitted.  Capture with `caplog.at_level(logging.WARNING)`.

### TC-012 Case-Insensitive
Pass `"findings: normal study."` → `chunks[0].section == "FINDINGS"`.

---

## Constraints

- No real model downloads; word-split default tokenizer used throughout.
- `sys.path` setup at top of test file for import.
- File location: `backend/tests/test_chunker.py`.
