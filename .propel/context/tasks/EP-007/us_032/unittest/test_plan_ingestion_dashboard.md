# Test Plan — US_032: IngestionDashboard & ErrorLogModal

**Story:** US_032 — Ingestion Dashboard with Live Progress, Pause/Resume & Error Log
**Date:** 2026-05-29
**Stack:** Vitest 2.1.x + @testing-library/react 16.x + jsdom + @testing-library/user-event

---

## Test Files

| File | Target |
|------|--------|
| `frontend/src/__tests__/IngestionDashboard.test.jsx` | IngestionDashboard.jsx |
| `frontend/src/__tests__/ErrorLogModal.test.jsx` | ErrorLogModal.jsx |

---

## `IngestionDashboard.test.jsx` — 13 Tests

### Setup
```js
beforeEach(() => useAppStore.setState({ ingestionProgress: {} }));
afterEach(() => vi.restoreAllMocks());
vi.mock('@/api/client', () => ({ apiClient: { patch: vi.fn() } }));
```

| # | Test Name | Target | Assertion |
|---|-----------|--------|-----------|
| 1 | empty state renders AC-6 message | empty state | "No ingestion in progress" text visible |
| 2 | renders a row for each entry in ingestionProgress | folder rows | 2 entries → 2 rows with folder names |
| 3 | progress bar reflects percent value via style.width | progress bar | `width: "65%"` when percent=65 |
| 4 | progress bar has correct ARIA attributes | ARIA | `aria-valuenow="65"`, `aria-valuemin="0"`, `aria-valuemax="100"` |
| 5 | ETA line shows "N / M files — ETA X min" | ETA display | filesDone=3, filesTotal=10, eta_seconds=120 → "3 / 10 files" + "2 min" |
| 6 | ETA shows "Paused" when status=Paused | Paused ETA | "Paused" text present |
| 7 | ETA shows "Complete" when status=Indexed | Complete ETA | "Complete" text present |
| 8 | Pause button calls apiClient.patch with action:"pause" | Pause AC-3 | click → `apiClient.patch('/ingest/folder', { folder, action:'pause' })` |
| 9 | Resume button calls apiClient.patch with action:"resume" | Resume AC-4 | when status=Paused, click → `action:'resume'` |
| 10 | Pause/Resume button disabled while API call is pending | pending guard | `disabled` attr while mock is pending |
| 11 | Pause failure shows error toast role="alert" | toast AC-3 | patch rejects → `role="alert"` visible |
| 12 | Completed row shows ✓ and no Pause button | complete edge | status=Indexed → ✓ visible; no Pause/Resume btn |
| 13 | error badge opens ErrorLogModal on click | modal AC-5 | click → modal with `role="dialog"` appears |

---

## `ErrorLogModal.test.jsx` — 11 Tests

### Setup
```js
const mockOnClose = vi.fn();
const triggerRef = { current: null };
const ERRORS = [
  { filename: 'scan_01.dcm', reason: 'Corrupt header', timestamp: '2026-05-29T10:00:00Z' },
  ...
];
```

| # | Test Name | Target | Assertion |
|---|-----------|--------|-----------|
| 1 | renders modal with correct aria attributes | ARIA | `role="dialog"`, `aria-modal="true"`, `aria-labelledby` |
| 2 | renders one error entry per error | error list | 2 errors → 2 `<li>` elements |
| 3 | each error shows filename, reason, formatted timestamp | entry content | all three fields visible |
| 4 | Close button dismisses modal (calls onClose) | close | click close → `onClose` called |
| 5 | Esc key calls onClose | Esc key | `fireEvent.keyDown(document, { key: 'Escape' })` → onClose called |
| 6 | backdrop click calls onClose | backdrop | click on backdrop div → onClose called |
| 7 | >100 errors shows truncation note | truncation | 101 errors → "Showing 100 of 101 errors" text |
| 8 | >100 errors shows "Download error log" button | download btn | button visible when >100 errors |
| 9 | ≤100 errors does NOT show truncation note | normal | 3 errors → no "Showing" text |
| 10 | filenames rendered as text nodes (no innerHTML) | OWASP A03 | `innerHTML` of `<li>` does not contain raw HTML from filename |
| 11 | empty errors array shows "No errors logged." | empty | 0 errors → "No errors logged." text |
