# Test Plan — Frontend SourceSidebar & ImageViewer (US_029)

## Test Files

| File | Component Under Test |
|------|---------------------|
| `frontend/src/__tests__/ImageViewer.test.jsx` | `ImageViewer` |
| `frontend/src/__tests__/SourceSidebar.test.jsx` | `SourceSidebar` |

---

## `ImageViewer.test.jsx`

| # | Test | Assertion |
|---|------|-----------|
| 1 | renders image with correct src and alt | `<img>` src = imageUrl, alt = fileName |
| 2 | renders × close button | `getByRole('button', { name: /close/i })` present |
| 3 | Esc key calls onClose | spy called once |
| 4 | × button click calls onClose | spy called once |
| 5 | backdrop click calls onClose | click outside image fires spy |
| 6 | click ON image does NOT call onClose | click on img does not fire spy |
| 7 | auto-focuses close button on mount | `document.activeElement` = close button |
| 8 | Tab key is trapped (focus stays on close button) | `document.activeElement` still close button after Tab |
| 9 | popstate event calls onClose | `window.dispatchEvent(new PopStateEvent('popstate'))` → spy called |
| 10 | has `role="dialog"` and `aria-modal="true"` | attribute assertions |

---

## `SourceSidebar.test.jsx`

| # | Test | Assertion |
|---|------|-----------|
| 1 | empty state when activeSources = [] | "Sources will appear here" text visible |
| 2 | text source card renders folder, fileName, page | correct text nodes visible |
| 3 | text source card preview truncated to 120 chars | preview text ≤ 120 chars |
| 4 | text source card title attr = first 300 chars | `element.title` value correct |
| 5 | image thumbnails rendered in grid | `grid grid-cols-3` wrapper + `<img>` with correct alt |
| 6 | thumbnail click opens ImageViewer | lightbox `role="dialog"` appears |
| 7 | thumbnail Enter key opens ImageViewer | keyboard dispatch → lightbox appears |
| 8 | broken image shows placeholder, click does not open lightbox | `onError` triggers fallback; click → no dialog |
| 9 | >20 sources shows "Showing top 20 sources" label | exactly 20 cards rendered + label text |
| 10 | activeCitation matching source applies highlight ring | card has `ring-yellow-400` class |
| 11 | highlight ring removed after 1.5 s (timer mock) | class absent after `vi.advanceTimersByTime(1500)` |
| 12 | activeCitation non-matching → no highlight | no `ring-yellow-400` class anywhere |
| 13 | aria-live region text set on citation highlight | `.sr-only` div text updated |
| 14 | sidebar scrolls to top when activeSources changes | `containerRef.scrollTop` reset to 0 |

---

## Tooling Notes

- `vi.useFakeTimers()` / `vi.advanceTimersByTime(1500)` for highlight ring duration tests
- `vi.stubGlobal('history', ...)` or `vi.spyOn(window.history, 'pushState')` for popstate tests
- Zustand store reset in `beforeEach` via `useAppStore.setState(initialState)`
- `fireEvent.keyDown(el, { key: 'Escape' })` for Esc tests
- `fireEvent.error(imgEl)` for broken-image placeholder test
