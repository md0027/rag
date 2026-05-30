# Task - task_002_fe_chatpanel_components

## Requirement Reference
- User Story: US_028
- Story Location: .propel/context/tasks/EP-006/us_028/us_028.md
- Acceptance Criteria:
    - AC-1: `ChatPanel.jsx` renders `messages` in chronological order; user = right-aligned `bg-blue-100`; assistant = left-aligned `bg-gray-100`; markdown via `react-markdown`
    - AC-2: SSE via `createEventSource("/chat")`; tokens append to in-progress bubble; pulsing cursor while streaming; committed to store on `[DONE]`
    - AC-3: Regex extracts `[folder/file, page N]` / `[folder/file, section "X"]` markers; replaced with `CitationBadge`; click dispatches to `activeCitation`
    - AC-4: Enter submits; Shift+Enter newline; send button disabled + spinner while streaming; textarea clears on submit
    - AC-5: Auto-scroll to bottom if within 50px; no interrupt if scrolled up; "Scroll to bottom" button when not at bottom
    - AC-6: `onerror` shows "Answer could not be retrieved — please try again."; retains prior messages; re-enables send button
- Edge Cases:
    - Empty/whitespace input → send disabled + Enter no-op
    - Concurrent streams → send stays disabled until current stream ends
    - No citation markers → plain markdown, no error
    - Malformed citation → badge renders with label, click is no-op
    - Very long responses (>10 000 chars) → scroll contains height
    - `rehype-raw` NOT enabled — no raw HTML injection (XSS guard)

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | Yes |
| **Figma URL** | N/A |
| **Wireframe Status** | PENDING |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | TODO: Provide wireframe when EP-006 design assets are delivered |
| **Screen Spec** | N/A |
| **UXR Requirements** | Keyboard-scrollable list; citation badge `title` attr; send button `aria-label`; streaming perceivable within 100ms |
| **Design Tokens** | User bubble: `bg-blue-100 dark:bg-blue-900`; assistant: `bg-gray-100 dark:bg-gray-800`; badge: `bg-amber-200 dark:bg-amber-700 text-xs rounded-full px-2 py-0.5` |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Library | react-markdown | ^9.x |
| Library | Zustand | ^5.x |

## Task Overview

Create `CitationBadge.jsx`, `MessageBubble.jsx`, and `ChatPanel.jsx`, then wire `ChatPanel` into `App.jsx`. The ChatPanel manages SSE streaming, auto-scroll, and input state internally; it reads/writes global state via Zustand.

## Dependent Tasks

- `task_001_fe_store_extension_and_deps` — `activeCitation` and `react-markdown` must exist

## Impacted Components

- **CREATE** `frontend/src/components/CitationBadge.jsx`
- **CREATE** `frontend/src/components/MessageBubble.jsx`
- **CREATE** `frontend/src/components/ChatPanel.jsx`
- **MODIFY** `frontend/src/App.jsx` — render `<ChatPanel />`

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `frontend/src/components/CitationBadge.jsx` | Citation pill with title attr and click handler |
| CREATE | `frontend/src/components/MessageBubble.jsx` | Message card with markdown + citation parsing |
| CREATE | `frontend/src/components/ChatPanel.jsx` | Full chat panel with SSE, input, auto-scroll |
| MODIFY | `frontend/src/App.jsx` | Render ChatPanel as main content |

## Implementation Checklist

- [ ] `CitationBadge.jsx`: renders `bg-amber-200 dark:bg-amber-700` pill; `title` attr = full citation string; `onClick` calls `setActiveCitation`
- [ ] `MessageBubble.jsx`: uses `react-markdown` (no `rehype-raw`); parses citation regex; replaces markers with `CitationBadge`; role/alignment per message role
- [ ] `ChatPanel.jsx`: message list with `overflow-y-auto` scroll container + `useRef` for bottom detection
- [ ] `ChatPanel.jsx`: SSE via `createEventSource`; close on `[DONE]` or error; tokens appended to `streamingText` local state
- [ ] `ChatPanel.jsx`: auto-scroll logic — scroll if within 50px of bottom; "Scroll to bottom" button otherwise
- [ ] `ChatPanel.jsx`: input area — Enter submits; Shift+Enter newline; disabled + spinner while streaming
- [ ] `ChatPanel.jsx`: error state — show "Answer could not be retrieved — please try again." in bubble on `onerror`
- [ ] `App.jsx`: replace placeholder content with `<ChatPanel />`
