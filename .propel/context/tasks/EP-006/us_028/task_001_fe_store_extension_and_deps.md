# Task - task_001_fe_store_extension_and_deps

## Requirement Reference
- User Story: US_028
- Story Location: .propel/context/tasks/EP-006/us_028/us_028.md
- Acceptance Criteria:
    - AC-3: `activeCitation` state in Zustand store; clicking a `CitationBadge` dispatches to `activeCitation`
    - AC-2: `react-markdown` dependency required for message rendering
- Edge Cases:
    - Malformed citation dispatches to `activeCitation` but SourceSidebar gracefully handles no matching source

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |
| **Wireframe Status** | N/A |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | N/A |
| **Screen Spec** | N/A |
| **UXR Requirements** | N/A |
| **Design Tokens** | N/A |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Library | Zustand | ^5.x |
| Library | react-markdown | ^9.x |

## Task Overview

Extend the Zustand store with `activeCitation: null` + `setActiveCitation` action, and add `react-markdown` to `package.json` dependencies.

## Dependent Tasks

None.

## Impacted Components

- **MODIFY** `frontend/src/store/appStore.js` — add `activeCitation` state + `setActiveCitation`
- **MODIFY** `frontend/package.json` — add `react-markdown ^9`

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | `frontend/src/store/appStore.js` | Add `activeCitation: null` + `setActiveCitation` |
| MODIFY | `frontend/package.json` | Add `react-markdown ^9` |

## Implementation Checklist

- [ ] `appStore.js`: `activeCitation: null` in initial state
- [ ] `appStore.js`: `setActiveCitation: (citation) => set({ activeCitation: citation })`
- [ ] `package.json`: `"react-markdown": "^9.0.1"` in dependencies
