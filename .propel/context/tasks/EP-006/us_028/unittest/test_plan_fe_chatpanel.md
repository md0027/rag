# Test Plan — Frontend ChatPanel (US_028)

## Test Files

| File | Component Under Test |
|------|---------------------|
| `frontend/src/__tests__/CitationBadge.test.jsx` | `CitationBadge` |
| `frontend/src/__tests__/MessageBubble.test.jsx` | `MessageBubble` |
| `frontend/src/__tests__/ChatPanel.test.jsx` | `ChatPanel` |
| `frontend/src/__tests__/client_postStream.test.js` | `postStream` in `client.js` |

---

## `CitationBadge.test.jsx`

| # | Test | Assertion |
|---|------|-----------|
| 1 | renders label text | `getByText(label)` is in the document |
| 2 | renders with `title` attribute = full citation | `getByTitle(citation)` exists |
| 3 | calls `onClick` with citation when clicked | spy called once |
| 4 | renders correct Tailwind colour classes | `bg-amber-200` present in className |

---

## `MessageBubble.test.jsx`

| # | Test | Assertion |
|---|------|-----------|
| 1 | renders plain text (no citations) | text content present, no badges |
| 2 | user message aligns right | container has `justify-end` class |
| 3 | assistant message aligns left | container has `justify-start` class |
| 4 | citation markers replaced by CitationBadge pills | badge with correct label rendered |
| 5 | page citation `[file, page 3]` → badge | badge renders |
| 6 | section citation `[file, section "Intro"]` → badge | badge renders |
| 7 | no citation markers → no badges, no errors | no badge elements in DOM |
| 8 | streaming cursor rendered when `isStreaming=true` | `animate-pulse` span present |
| 9 | no streaming cursor when `isStreaming=false` | `animate-pulse` span absent |
| 10 | badge click dispatches `setActiveCitation` | store `activeCitation` updated |

---

## `ChatPanel.test.jsx`

| # | Test | Assertion |
|---|------|-----------|
| 1 | empty placeholder shown when no messages | "Ask a radiology question" text visible |
| 2 | existing messages rendered | MessageBubble count matches store |
| 3 | send button disabled when input empty | `disabled` attribute present |
| 4 | send button enabled when input non-empty | `disabled` attribute absent |
| 5 | Enter key calls `postStream` and clears input | input cleared, streaming starts |
| 6 | Shift+Enter does not submit | `postStream` not called |
| 7 | user message appended to store on submit | store contains user message |
| 8 | streaming bubble appears during stream | `isStreaming` bubble visible |
| 9 | `[DONE]` commits assistant message to store | store contains assistant message |
| 10 | stream error renders error bubble | error text "Answer could not be retrieved" visible |
| 11 | send button disabled during streaming | `disabled` present while stream active |
| 12 | send button re-enabled after stream ends | `disabled` absent after completion |

---

## `client_postStream.test.js`

| # | Test | Assertion |
|---|------|-----------|
| 1 | yields SSE token from `data: hello` chunk | async iterator yields `"hello"` |
| 2 | yields `[DONE]` token | async iterator yields `"[DONE]"` |
| 3 | handles chunked data across multiple reads | concatenated tokens correct |
| 4 | throws on non-OK HTTP status | rejects with `Error("HTTP 500")` |
| 5 | handles empty data lines (heartbeats) | skips blank lines, no errors |

---

## Tooling Notes

- `vitest` + `@testing-library/react` + `jsdom`
- `postStream` tests use `vi.stubGlobal('fetch', mockFetch)` with a `ReadableStream` body
- Zustand store reset in `beforeEach` via `useAppStore.setState(initialState)`
- `react-markdown` renders in jsdom — verify it is importable without additional mocks
