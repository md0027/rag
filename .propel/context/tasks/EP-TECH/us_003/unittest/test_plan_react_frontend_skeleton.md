# Unit Test Plan — task_003_react_frontend_skeleton

## Requirement Reference
- User Story: us_003
- Task: task_003_react_frontend_skeleton.md
- Test Location: `frontend/src/__tests__/`
- Acceptance Criteria Under Test:
    - AC-1: App.jsx renders without error; src/ structure with component placeholders
    - AC-2: No TypeScript files in the project (verified structurally)
    - AC-3: Tailwind config covers correct content paths (verified structurally)
    - AC-5: App renders the expected shell page content

## Test Framework
| Attribute | Value |
|-----------|-------|
| Framework | Vitest 2.x + @testing-library/react + jsdom |
| Test files | `frontend/src/__tests__/App.test.jsx`, `frontend/src/__tests__/Placeholder.test.jsx` |
| Config | `vitest.config.js` (separate from vite.config.js to avoid prod bundle impact) |
| Coverage target | ≥ 80% of App.jsx + Placeholder.jsx lines |

## Test Dependencies (devDependencies additions)
```
vitest
@testing-library/react
@testing-library/jest-dom
@testing-library/user-event
jsdom
```

## Test Cases

### App.jsx Tests — `App.test.jsx`

#### TC-001 — App renders without throwing
- **Test ID**: `test_app_renders`
- **Given**: React testing environment
- **When**: `<App />` is rendered
- **Then**: No error thrown; container is in the document
- **Type**: Happy path

#### TC-002 — App renders heading text
- **Test ID**: `test_app_shows_heading`
- **Given**: `<App />` is rendered
- **When**: Screen is queried for heading
- **Then**: Heading with text "Radiology RAG" is present
- **Type**: Happy path

#### TC-003 — App renders descriptive subtext
- **Test ID**: `test_app_shows_subtext`
- **Given**: `<App />` is rendered
- **When**: Screen is queried for descriptive text
- **Then**: Paragraph mentioning "EP-006" is present (confirms placeholder text)
- **Type**: Happy path

### Placeholder.jsx Tests — `Placeholder.test.jsx`

#### TC-004 — Placeholder renders with default label
- **Test ID**: `test_placeholder_default_label`
- **Given**: `<Placeholder />` rendered with no props
- **When**: Text content is queried
- **Then**: Contains "Component — not yet implemented"
- **Type**: Happy path

#### TC-005 — Placeholder renders with custom label
- **Test ID**: `test_placeholder_custom_label`
- **Given**: `<Placeholder label="ChatPanel" />` rendered
- **When**: Text content is queried
- **Then**: Contains "ChatPanel — not yet implemented"
- **Type**: Happy path

## Test File Structure
```
frontend/
├── vitest.config.js                     ← NEW
├── package.json                         ← UPDATE (add vitest devDeps)
└── src/
    └── __tests__/
        ├── App.test.jsx                 ← NEW (TC-001 to TC-003)
        └── Placeholder.test.jsx        ← NEW (TC-004 to TC-005)
```

## Mocking Strategy
- No API calls in scaffold components — no mocking needed
- Tailwind CSS classes are not evaluated in jsdom; class presence is not asserted (would be E2E concern)

## Coverage Targets
| Module | Required Coverage |
|--------|------------------|
| `src/App.jsx` | ≥ 80% |
| `src/components/Placeholder.jsx` | ≥ 80% |

## Validation Checklist
- [ ] TC-001 to TC-003 pass (App.jsx)
- [ ] TC-004 to TC-005 pass (Placeholder.jsx)
- [ ] `npm run test` exits 0
- [ ] No TypeScript test files (all .test.jsx extension)
