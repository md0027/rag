---
task_id: task_002
story_id: US_032
parent_epic: EP-007
type: frontend
status: not-started
ui_impact: Yes
---

# Task 002 — FE: ErrorLogModal Component

## Objective
Create `frontend/src/components/ErrorLogModal.jsx` — a scrollable overlay dialog listing failed
files for a folder ingestion job (filename, reason, timestamp). Opened by clicking the error badge
in IngestionDashboard. Includes keyboard focus trap, Esc/Close dismissal, >100 truncation, and
download as .txt.

## Acceptance Criteria Coverage
- AC-5: Lists failed files (filename, reason, timestamp); scrollable; Esc/Close dismissal

## Implementation Details

### Component: `ErrorLogModal.jsx`

**Props:**
```js
{
  folderName: string,
  errors: Array<{ filename: string, reason: string, timestamp: string }>,
  onClose: () => void,
  triggerRef: React.RefObject  // focus target on close
}
```

**Features:**
- `role="dialog" aria-modal="true" aria-label="Error log for {folderName}"`
- `fixed inset-0 bg-black/80 z-50` backdrop; click backdrop → close
- Max 100 errors shown; "Showing 100 of N errors" note + "Download error log" button for >100
- Download: `<a download="{folderName}-errors.txt">` via `URL.createObjectURL(new Blob([text]))`; cleanup with `URL.revokeObjectURL` after click
- Error file names and messages rendered as React text nodes (OWASP A03 — no dangerouslySetInnerHTML)
- Focus trap: Tab cycles within modal; auto-focus "Close" button on open; return focus to `triggerRef` on close
- Esc key → close
- `aria-label` on close button: "Close error log"

**Error row format:**
```
[filename]
[reason]     [timestamp (locale string)]
```

## Dependencies
- `react` (useEffect, useRef, useCallback)
- Props from IngestionDashboard
