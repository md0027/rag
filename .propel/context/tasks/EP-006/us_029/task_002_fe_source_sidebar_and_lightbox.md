# Task - task_002_fe_source_sidebar_and_lightbox

## Requirement Reference
- User Story: US_029
- Story Location: .propel/context/tasks/EP-006/us_029/us_029.md
- Acceptance Criteria:
    - AC-1: Source cards — folder, filename, page, 120-char preview; ranked order; `line-clamp-3`; `title` with first 300 chars
    - AC-2: Image thumbnails 80×80px in `grid grid-cols-3 gap-2`; alt = filename; broken-image placeholder on 404
    - AC-3: ImageViewer — `fixed inset-0 bg-black/85 flex items-center justify-center z-50`; max 90vw×90vh centred; × button `absolute top-4 right-4`
    - AC-4: Close on Esc, × button, or backdrop click; popstate listener for browser back; no state loss
    - AC-5: Empty state: "Sources will appear here after your first question." in `text-gray-400`
    - AC-6: `activeCitation` match → smooth scroll to card + `ring-2 ring-yellow-400` for 1.5s; `aria-live="polite"` announcement
- Edge Cases:
    - Image 404 → placeholder, no lightbox open
    - >20 sources → "Showing top 20 sources" label + `overflow-y: auto`
    - Lightbox focus trap: Tab confined to close button via `inert` or equivalent
    - Sources replaced → scroll sidebar to top on update

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | Yes |
| **Figma URL** | N/A |
| **Wireframe Status** | PENDING |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | TODO: Provide wireframe when EP-006 design assets are delivered |
| **Screen Spec** | SourceSidebar ~320px; cards `rounded-lg shadow-sm dark:bg-gray-800`; thumbnails `grid grid-cols-3 gap-2`; lightbox `fixed inset-0 bg-black/85 z-50` |
| **UXR Requirements** | Keyboard-only lightbox (Enter to open, Esc to close); focus trap in lightbox; `aria-live` ring announcement; `role="img"` + `aria-label` on lightbox image |
| **Design Tokens** | Source card: `bg-white dark:bg-gray-800 rounded-lg shadow-sm`; highlight: `ring-2 ring-yellow-400`; close button: `absolute top-4 right-4 text-white text-2xl font-bold hover:text-gray-300` |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Library | Zustand | ^5.x |

## Task Overview

Create `SourceSidebar.jsx` (source cards + thumbnails + citation highlight) and `ImageViewer.jsx` (fullscreen lightbox with focus trap and popstate close).

## Dependent Tasks

- `task_001_fe_store_and_app_layout` — `activeSources` Zustand state must exist

## Impacted Components

- **CREATE** `frontend/src/components/SourceSidebar.jsx`
- **CREATE** `frontend/src/components/ImageViewer.jsx`

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `frontend/src/components/SourceSidebar.jsx` | Sidebar with source cards, thumbnails, citation highlight |
| CREATE | `frontend/src/components/ImageViewer.jsx` | Fullscreen lightbox with keyboard/backdrop/popstate close |

## Implementation Checklist

- [x] `SourceSidebar.jsx`: reads `activeSources` + `activeCitation` from Zustand
- [x] `SourceSidebar.jsx`: empty state when `activeSources.length === 0`
- [x] `SourceSidebar.jsx`: text source cards — folder, fileName, page, 120-char preview; `line-clamp-3`; `title` first 300 chars
- [x] `SourceSidebar.jsx`: image thumbnails `grid grid-cols-3 gap-2`, 80×80px; broken-image fallback
- [x] `SourceSidebar.jsx`: >20 sources → display only first 20 + "Showing top 20 sources" label
- [x] `SourceSidebar.jsx`: `activeCitation` match logic (folder+fileName+page); scroll to card + 1.5s `ring-2 ring-yellow-400`; `aria-live="polite"`
- [x] `SourceSidebar.jsx`: `useRef` per card for scroll target; `useEffect` on `activeCitation` change
- [x] `ImageViewer.jsx`: `fixed inset-0 bg-black/85 flex items-center justify-center z-50` overlay
- [x] `ImageViewer.jsx`: image `max-w-[90vw] max-h-[90vh] object-contain`; `role="img"` + `aria-label`
- [x] `ImageViewer.jsx`: × button `absolute top-4 right-4 text-white text-2xl font-bold hover:text-gray-300`
- [x] `ImageViewer.jsx`: close on Esc keydown, × click, or backdrop click
- [x] `ImageViewer.jsx`: `popstate` listener to close on browser back button
- [x] `ImageViewer.jsx`: focus trap — Tab intercepted; auto-focus close button on mount
- [x] `ImageViewer.jsx`: thumbnail keyboard — `onKeyDown` Enter/Space opens lightbox; thumbnails have `tabIndex={0}`
