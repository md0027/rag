---
task_id: task_003
story_id: US_033
parent_epic: EP-007
type: frontend
status: not-started
ui_impact: Yes
---

# Task 003 — FE: FOUC Prevention & App.jsx Header Integration

## Objective
1. Add inline `<script>` to `index.html` `<head>` for FOUC prevention (reads localStorage + matchMedia).
2. Add `ProviderSelector` and `DarkModeToggle` to App.jsx header (right-aligned).

## index.html script
```html
<script>
  (function () {
    var t = localStorage.getItem('theme');
    if (t === 'dark' || (!t && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
      document.documentElement.classList.add('dark');
    }
  })();
</script>
```

## App.jsx changes
- Import ProviderSelector, DarkModeToggle
- Add both to the header's right slot (alongside / replacing ModalityFilter positioning)
- Header right section: `<div className="flex items-center gap-2"> <ProviderSelector /> <DarkModeToggle /> </div>`
- ModalityFilter stays in header but only for chat view
