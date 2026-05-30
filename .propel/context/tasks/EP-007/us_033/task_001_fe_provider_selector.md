---
task_id: task_001
story_id: US_033
parent_epic: EP-007
type: frontend
status: not-started
ui_impact: Yes
---

# Task 001 — FE: ProviderSelector Component

## Objective
Create `frontend/src/components/ProviderSelector.jsx` — a styled native `<select>` dropdown that
reads `activeProvider` from Zustand and updates it on change.

## Notes
`@radix-ui/react-select` is not in `package.json`. Using styled native `<select>` with Tailwind
instead of shadcn/ui Select (same UX, no extra dependency).

## Implementation Details

**Providers:**
```js
const VALID_PROVIDERS = ['claude', 'ollama', 'gemini'];
const PROVIDER_OPTIONS = [
  { value: 'claude', label: 'Claude (Anthropic)' },
  { value: 'ollama', label: 'Ollama (Local)' },
  { value: 'gemini', label: 'Gemini (Google)' },
];
```

**Edge case:** `activeProvider` is invalid → reset to 'claude' via `useEffect`.

**ARIA:** `aria-label="AI provider selection"`
