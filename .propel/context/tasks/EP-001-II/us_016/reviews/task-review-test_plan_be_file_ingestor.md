# Test Implementation Analysis — test_plan_be_file_ingestor (US_016)

## Coverage vs Plan

| Plan TC | Test function | Status |
|---------|---------------|--------|
| TC-001 | `test_compute_file_hash_known_content` | ✅ |
| TC-002 | `test_compute_file_hash_empty_file` | ✅ |
| TC-003 | `test_should_skip_when_done_same_hash` | ✅ |
| TC-004 | `test_should_not_skip_when_hash_differs` | ✅ |
| TC-005 | `test_should_not_skip_when_no_row` | ✅ |
| TC-006 | `test_ingest_file_success_transitions_to_done` | ✅ |
| TC-007 | `test_ingest_file_sets_total_chunks_after_parse` | ✅ |
| TC-008 | `test_ingest_file_store_fn_called_once_per_chunk` | ✅ |
| TC-009 | `test_skip_already_done_same_hash` | ✅ |
| TC-010 | `test_reprocess_when_hash_differs` | ✅ |
| TC-011 | `test_in_progress_reset_on_first_call_per_folder` | ✅ |
| TC-012 | `test_reset_only_once_per_folder_per_closure` | ✅ |
| TC-013 | `test_parse_exception_updates_state_to_error` | ✅ |
| TC-014 | `test_exception_is_reraised_after_state_update` | ✅ |
| TC-015 | `test_store_exception_updates_state_to_error` | ✅ |
| TC-016 | `test_missing_file_raises_and_marks_error` | ✅ |
| TC-017 | `test_zero_chunk_file_transitions_to_done` | ✅ |
| TC-018 | `test_error_row_reprocessed_on_next_run` | ✅ |
| TC-019 | `test_set_file_error_stores_message` | ✅ |
| TC-020 | `test_reset_in_progress_returns_count` | ✅ |
| TC-021 | `test_update_total_chunks_persists` | ✅ |
| TC-022 | `test_update_chunks_done_persists` | ✅ |

**Total: 22 tests — all plan items covered.**

## Test Design Notes

- **Real SQLite via `tmp_path`**: each test gets an isolated DB file, so there
  are no cross-test state leaks and no mocking of `StateTracker` internals.
- **`_read_state` helper**: reads the raw `ingestion_state` row via a direct
  `sqlite3` connection to verify the actual persisted values, not just the
  tracker's public API.
- **TC-012 (reset once per folder)**: uses a spy closure to monkey-patch
  `tracker.reset_in_progress_to_pending` and count invocations — avoids
  introducing `unittest.mock` but verifies the single-reset guarantee precisely.
- **TC-015 (store exception)**: verifies `call_count[0] == 2` to confirm chunk 0
  succeeded and chunk 1 raised — validating mid-loop error isolation.
- **TC-018 (error row reprocessed)**: this test documents the intentional design
  decision that `error` rows with unchanged hash are re-processed (not skipped like
  `done` rows), giving corrupt files another chance to succeed.

## Potential Brittle Points

- None identified. No timing assertions, no external processes, no network.

## Verdict

**PASS** — test plan fully implemented. Ready to run.
