# Test Plan — US_033: ProviderSelector & DarkModeToggle

**Story:** US_033 — Provider Selector Dropdown & Dark/Light Mode Toggle
**Date:** 2026-05-29
**Stack:** Vitest 2.1.x + @testing-library/react 16.x + jsdom

---

## Test Files

| File | Target |
|------|--------|
| `frontend/src/__tests__/ProviderSelector.test.jsx` | ProviderSelector.jsx |
| `frontend/src/__tests__/DarkModeToggle.test.jsx` | DarkModeToggle.jsx |

---

## `ProviderSelector.test.jsx` — 7 Tests

### Setup
```js
beforeEach(() => useAppStore.setState({ activeProvider: 'claude' }));
```

| # | Test Name | Target | Assertion |
|---|-----------|--------|-----------|
| 1 | renders all three provider options | AC-1 | 3 `<option>` elements with correct labels |
| 2 | pre-selects the current activeProvider from Zustand | AC-1 | `<select>.value === 'claude'` initially |
| 3 | changing selection updates Zustand activeProvider | AC-2 | change to 'ollama' → `useAppStore.getState().activeProvider === 'ollama'` |
| 4 | has aria-label "AI provider selection" | ARIA | `getByLabelText('AI provider selection')` |
| 5 | ignores invalid option values (allow-list guard) | OWASP A03 | programmatic `fireEvent.change` with `value='malicious'` → Zustand unchanged |
| 6 | resets to 'claude' when activeProvider is invalid | edge case | `setActiveProvider('unknown')` → after render, `activeProvider === 'claude'` |
| 7 | selected label is visible in collapsed dropdown | AC-2 | select `value` equals the option value |

---

## `DarkModeToggle.test.jsx` — 8 Tests

### Setup
```js
beforeEach(() => {
  document.documentElement.classList.remove('dark');
  localStorage.clear();
});
afterEach(() => {
  document.documentElement.classList.remove('dark');
});
```

| # | Test Name | Target | Assertion |
|---|-----------|--------|-----------|
| 1 | renders Moon icon in light mode | AC-3 | Moon SVG present; aria-label "Switch to dark mode" |
| 2 | renders Sun icon when initialized in dark mode | AC-3 | pre-add `dark` class → Sun SVG; aria-label "Switch to light mode" |
| 3 | clicking adds `dark` class to `<html>` | AC-3 | click → `document.documentElement.classList.contains('dark')` === true |
| 4 | clicking sets localStorage["theme"] to "dark" | AC-3 | click → `localStorage.getItem('theme') === 'dark'` |
| 5 | clicking again removes `dark` class | AC-4 | click twice → classList no longer has 'dark' |
| 6 | clicking again sets localStorage["theme"] to "light" | AC-4 | click twice → `localStorage.getItem('theme') === 'light'` |
| 7 | icon switches from Moon to Sun after click | AC-3 | click → Sun visible; Moon gone |
| 8 | localStorage failure is silent (no error thrown) | AC-5 edge | stub localStorage.setItem to throw → click → no error; `dark` class still added |
