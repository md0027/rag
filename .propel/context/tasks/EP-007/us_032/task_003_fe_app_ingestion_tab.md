---
task_id: task_003
story_id: US_032
parent_epic: EP-007
type: frontend
status: not-started
ui_impact: Yes
---

# Task 003 — FE: App.jsx — Add Ingestion Tab

## Objective
Add an 'ingestion' tab to the existing Chat | Folders view toggle in `App.jsx` so users can navigate
to the `IngestionDashboard` view.

## Changes
- Add `'ingestion'` to `VIEWS` array
- Import `IngestionDashboard`
- Add conditional render block for `activeView === 'ingestion'`
- Tab label: "Ingestion"

## Dependencies
- `./components/IngestionDashboard`
