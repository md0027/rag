# Task - task_001_fe_store_and_app_layout

## Requirement Reference
- User Story: US_029
- Story Location: .propel/context/tasks/EP-006/us_029/us_029.md
- Acceptance Criteria:
    - AC-1: `activeSources` Zustand state must exist for SourceSidebar to read source cards
    - AC-5: Sidebar column always visible (requires App layout to include it)
    - AC-6: `activeCitation` already in store (US_028); sidebar reads it for scroll+highlight
- Edge Cases:
    - Sources updated mid-conversation → `setActiveSources` replaces array entirely (not merges)

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | Yes |
| **Figma URL** | N/A |
| **Wireframe Status** | PENDING |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | TODO: Provide wireframe when EP-006 design assets are delivered |
| **Screen Spec** | Two-column layout: chat left, sidebar right (~320px) |
| **UXR Requirements** | Sidebar scrolls independently of chat panel |
| **Design Tokens** | Sidebar width ~320px; stays visible even with empty state |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Library | Zustand | ^5.x |

## Task Overview

Extend the Zustand store with `activeSources: []` + `setActiveSources`, then update `App.jsx` to render a two-column layout with `ChatPanel` on the left and `SourceSidebar` on the right.

## Dependent Tasks

None.

## Impacted Components

- **MODIFY** `frontend/src/store/appStore.js` — add `activeSources` state + `setActiveSources`
- **MODIFY** `frontend/src/App.jsx` — two-column layout with SourceSidebar

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | `frontend/src/store/appStore.js` | Add `activeSources: []` + `setActiveSources` |
| MODIFY | `frontend/src/App.jsx` | Add two-column layout, import SourceSidebar |

## Implementation Checklist

- [x] `appStore.js`: `activeSources: []` in initial state
- [x] `appStore.js`: `setActiveSources: (sources) => set({ activeSources: sources })` — full replacement
- [x] `App.jsx`: two-column layout — `flex-1 flex overflow-hidden`; chat in `flex-1 min-w-0`; sidebar fixed `w-80`
- [x] `App.jsx`: import and render `<SourceSidebar />` in right column
