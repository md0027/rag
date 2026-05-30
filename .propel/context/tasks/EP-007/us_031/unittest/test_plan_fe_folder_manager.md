# Test Plan — US_031: FolderManager & FolderSelector

**Story:** US_031 — FolderManager View & FolderSelector Checkboxes
**Date:** 2025-05-29
**Stack:** Vitest 2.1.x + @testing-library/react 16.x + jsdom + @testing-library/user-event

---

## Test Files

| File | Target |
|------|--------|
| `frontend/src/__tests__/FolderSelector.test.jsx` | FolderSelector.jsx |
| `frontend/src/__tests__/FolderManager.test.jsx` | FolderManager.jsx |

---

## `FolderSelector.test.jsx` — 8 Tests

### Setup
```js
beforeEach(() => {
  useAppStore.setState({ selectedFolders: [], setSelectedFolders: ... })
});
```

| # | Test Name | Target | Assertion |
|---|-----------|--------|-----------|
| 1 | renders empty state when folders=[] | empty state | "No folders available." text visible |
| 2 | renders a checkbox for each folder | checkbox list | 3 folders → 3 checkboxes + labels |
| 3 | Select All button is disabled when folders is empty | Select All | `disabled` attribute present when `folders=[]` |
| 4 | Select All selects all folders in Zustand | Select All | click → `selectedFolders` equals `folders` |
| 5 | Deselect All is disabled when nothing is selected | Deselect All | `disabled` when `selectedFolders = []` |
| 6 | Deselect All clears selectedFolders | Deselect All | click → `selectedFolders = []` |
| 7 | toggling a checkbox adds/removes it from selectedFolders | toggle | check folder A → selectedFolders contains A; uncheck → removed |
| 8 | checked state reflects Zustand selectedFolders | checked | pre-seeded selectedFolders → checkbox `checked` |

---

## `FolderManager.test.jsx` — 12 Tests

### Mocks
- `vi.mock('@/api/client')` — mock `apiClient.get`
- `vi.mock('@tanstack/react-query', ...)` — wrap real implementation; spy `useQuery`
- Wrap renders in `<QueryClientProvider>`

| # | Test Name | Target | Assertion |
|---|-----------|--------|-----------|
| 1 | shows loading skeleton while query is loading | isLoading=true | 3 skeleton divs with `animate-pulse`; `aria-busy="true"` |
| 2 | shows error banner when query fails | isError=true | `role="alert"` visible with backend error message |
| 3 | shows empty state when folders=[] | empty state | "No folders registered." text; "Register Folder" button |
| 4 | "Register Folder" button is disabled | empty state | `disabled` attribute |
| 5 | renders a card for each folder | folder list | 3 folders → 3 cards |
| 6 | FolderCard shows name, status badge, file count | card content | name, "Indexed" badge, "5 files indexed" |
| 7 | Error folder has border-l-4 class | error styling | `border-l-4 border-red-500` in class list |
| 8 | Error badge tooltip shows first error message | tooltip | `title` attr equals `errors[0]` |
| 9 | truncatePath truncates long paths with ellipsis | path display | path >40 chars → middle-ellipsis; full path in `title` |
| 10 | Indexing badge has animate-pulse | indexing badge | `animate-pulse` class present |
| 11 | shows "Showing all N folders" note for >50 folders | large list | rendered note when 51 folders passed |
| 12 | formatSize formats bytes correctly | formatSize | 1_500_000 → "1.5 MB"; 2_000_000_000 → "2.00 GB" |
