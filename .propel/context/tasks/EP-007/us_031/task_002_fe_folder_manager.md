# Task - task_002_fe_folder_manager

## Requirement Reference
- User Story: US_031
- Story Location: .propel/context/tasks/EP-007/us_031/us_031.md
- Acceptance Criteria:
    - AC-1: Cards — name, path (40-char middle-ellipsis), size MB/GB, file count, status badge
    - AC-2: `useQuery` polling `GET /folders` every 5s; loading skeleton; error banner after 3 retries
    - AC-5: Empty state with placeholder "Register Folder" button
    - AC-6: Error folder — `border-l-4 border-red-500`; error badge tooltip with first error message
- Edge Cases:
    - Path: 40-char middle-ellipsis + full path in `title` attribute
    - Never `dangerouslySetInnerHTML` for folder names (OWASP A03)
    - 0 files → "0 files indexed" + Pending badge
    - Indexing badge → `animate-pulse`
    - >50 folders → "Showing all N folders" note + `max-h-[70vh] overflow-y-auto`

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | Yes |
| **Figma URL** | N/A |
| **Wireframe Status** | PENDING |
| **Screen Spec** | Status badges: Indexed `bg-green-100 text-green-700`; Indexing `bg-amber-100 text-amber-700 animate-pulse`; Pending `bg-gray-100 text-gray-600`; Error `bg-red-100 text-red-700 border border-red-300` |
| **UXR Requirements** | Folder cards keyboard-focusable; status text label in badge (not colour only) |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Library | @tanstack/react-query | ^5.x |
| Library | axios | ^1.x |

## Task Overview

Create `FolderManager.jsx` with `useQuery` polling `GET /folders`, folder cards, status badges, loading skeleton, error banner, and empty state. Integrate into `App.jsx` with a "Chat / Folders" tab toggle.

## Dependent Tasks

None.

## Impacted Components

- **CREATE** `frontend/src/components/FolderManager.jsx`
- **MODIFY** `frontend/src/App.jsx` — tab toggle to show Chat or Folders view

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `frontend/src/components/FolderManager.jsx` | Folder list panel with polling, badges, skeletons |
| MODIFY | `frontend/src/App.jsx` | Tab toggle between Chat/Folders views |

## Implementation Checklist

- [ ] `FolderManager.jsx`: `useQuery({ queryKey: ['folders'], queryFn: ..., refetchInterval: 5000 })`
- [ ] `FolderManager.jsx`: loading skeleton (3 placeholder cards) on `isLoading`
- [ ] `FolderManager.jsx`: error banner when `isError` (after 3 retries)
- [ ] `FolderManager.jsx`: empty state (AC-5) when `folders.length === 0`
- [ ] `FolderManager.jsx`: `truncatePath(path, 40)` middle-ellipsis; `title` = full path
- [ ] `FolderManager.jsx`: `formatSize(sizeBytes)` — human-readable MB/GB
- [ ] `FolderManager.jsx`: status badge colours per status; Indexing badge `animate-pulse`
- [ ] `FolderManager.jsx`: error card `border-l-4 border-red-500`; error badge `title={errors[0]}`
- [ ] `FolderManager.jsx`: >50 folders → "Showing all N folders" note + `max-h-[70vh] overflow-y-auto`
- [ ] `App.jsx`: `activeView` state (`'chat'` | `'folders'`); tab buttons in header
