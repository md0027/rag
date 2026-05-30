---
task_id: task_002
story_id: US_033
parent_epic: EP-007
type: frontend
status: not-started
ui_impact: Yes
---

# Task 002 — FE: DarkModeToggle Component

## Objective
Create `frontend/src/components/DarkModeToggle.jsx` — icon button (Moon/Sun from lucide-react)
that toggles dark mode by adding/removing `dark` class on `document.documentElement` and persists
preference to `localStorage["theme"]`.

## Implementation Details

- Initial state: `useState(() => document.documentElement.classList.contains('dark'))`
- Toggle: add/remove `dark` class + `localStorage.setItem('theme', ...)` (silent catch)
- OS pref respected at page load (handled in index.html script, not here)
- ARIA: dynamic `aria-label` — "Switch to dark mode" / "Switch to light mode"
