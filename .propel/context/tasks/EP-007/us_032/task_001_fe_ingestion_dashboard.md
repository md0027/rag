---
task_id: task_001
story_id: US_032
parent_epic: EP-007
type: frontend
status: not-started
ui_impact: Yes
---

# Task 001 — FE: IngestionDashboard Component

## Objective
Create `frontend/src/components/IngestionDashboard.jsx` — a full-width panel that renders per-folder
live progress bars, ETA text, Pause/Resume controls, and error count badges. Reads from the
Zustand `ingestionProgress` state that is continuously updated by `useIngestionPoll` (US_030).

## Acceptance Criteria Coverage
- AC-1: Per-folder progress bars with N/M files and ETA text
- AC-2: Live re-render as ingestionProgress updates; CSS transition-width for smooth animation
- AC-3: Pause button → PATCH /ingest/folder { folder, action:"pause" }; switches to Resume + Paused badge
- AC-4: Resume button → PATCH /ingest/folder { folder, action:"resume" }; reverts to Pause + Indexing badge
- AC-5: Error badge opens ErrorLogModal
- AC-6: Empty state when ingestionProgress is empty

## Implementation Details

### Component: `IngestionDashboard.jsx`

```
frontend/src/components/IngestionDashboard.jsx
```

**ingestionProgress entry shape (from GET /ingest/status via EP-008):**
```js
{
  [folderName]: {
    percent: number,          // 0–100
    filesDone: number,
    filesTotal: number,
    status: "Indexing" | "Indexed" | "Paused" | "Pending" | "Error",
    eta_seconds: number,      // estimated seconds remaining (0 when complete)
    errors: Array<{ filename: string, reason: string, timestamp: string }>
  }
}
```

**ETA formatting rules:**
- status === "Paused" → "Paused"
- status === "Indexed" or percent === 100 → "Complete"
- status === "Pending" → "—"
- eta_seconds < 60 → "< 1 min"
- eta_seconds < 3600 → `${Math.round(eta_seconds / 60)} min`
- eta_seconds < 86400 → `${h}h ${m}min`
- eta_seconds >= 86400 → ">24h"

**Pause/Resume API:** `apiClient.patch('/ingest/folder', { folder: folderName, action })`

**Stall detection:** folder with status "Indexing" and percent === 0 for > 30s → "Stalled" badge

**Error toast:** transient 3s toast on API failure

**Layout per row:**
```
[folder name]  [progress bar (flex-1)] [ETA] [stalled badge?] [Pause/Resume btn] [error badge?]
```

**Progress bar styles:**
- Track: `bg-gray-200 dark:bg-gray-700 rounded-full h-2`
- Fill: `bg-blue-600 h-2 rounded-full transition-all duration-500`
- role="progressbar", aria-valuenow, aria-valuemin="0", aria-valuemax="100"

**Pause button:** `bg-amber-500 hover:bg-amber-600 text-white rounded px-3 py-1 text-sm`
**Error badge:** `bg-red-100 text-red-700 rounded-full px-2 py-0.5 text-xs cursor-pointer`

## Dependencies
- `@/store/appStore` — `ingestionProgress`
- `@/api/client` — `apiClient`
- `./ErrorLogModal` — opened by error badge click
