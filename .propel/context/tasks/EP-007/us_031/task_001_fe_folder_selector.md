# Task - task_001_fe_folder_selector

## Requirement Reference
- User Story: US_031
- Story Location: .propel/context/tasks/EP-007/us_031/us_031.md
- Acceptance Criteria:
    - AC-3: Checkboxes update Zustand `selectedFolders`; "Select All"/"Deselect All" control; persists across re-renders
    - AC-4: Already wired — ChatPanel reads `selectedFolders` from Zustand at submit (US_028); no new ChatPanel changes needed
- Edge Cases:
    - "Select All" disabled + `opacity-50` when folder list is empty
    - Folder names rendered as React text nodes (never `dangerouslySetInnerHTML`) — OWASP A03

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | Yes |
| **Figma URL** | N/A |
| **Wireframe Status** | PENDING |
| **Screen Spec** | Checkbox list; explicit `<label>` per checkbox; `aria-label="Select all folders"` on Select All button |
| **UXR Requirements** | `<label>` association for each checkbox; keyboard-navigable |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Library | Zustand | ^5.x |

## Task Overview

Create `FolderSelector.jsx` as a standalone checkbox list that reads folder names from props, writes to Zustand `selectedFolders`, and includes Select All / Deselect All. Integrate it into `SourceSidebar.jsx` as a "Filter by folder" section.

## Dependent Tasks

None.

## Impacted Components

- **CREATE** `frontend/src/components/FolderSelector.jsx`
- **MODIFY** `frontend/src/components/SourceSidebar.jsx` — add FolderSelector section at top

## Implementation Checklist

- [ ] `FolderSelector.jsx`: props `{ folders: string[] }` — list of folder names to show
- [ ] `FolderSelector.jsx`: reads `selectedFolders` + `setSelectedFolders` from Zustand
- [ ] `FolderSelector.jsx`: "Select All" button (`aria-label="Select all folders"`); disabled + `opacity-50` when `folders.length === 0`
- [ ] `FolderSelector.jsx`: "Deselect All" button to clear selection
- [ ] `FolderSelector.jsx`: explicit `<label>` for each `<input type="checkbox">`
- [ ] `FolderSelector.jsx`: folder names as React text nodes — no `dangerouslySetInnerHTML`
- [ ] `SourceSidebar.jsx`: import FolderSelector; pass folder names derived from `activeSources`
