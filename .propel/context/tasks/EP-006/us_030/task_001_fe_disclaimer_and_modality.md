# Task - task_001_fe_disclaimer_and_modality

## Requirement Reference
- User Story: US_030
- Story Location: .propel/context/tasks/EP-006/us_030/us_030.md
- Acceptance Criteria:
    - AC-1: ModalityFilter segmented control — three mutually exclusive options, initial "Both", active/inactive styles, updates Zustand `modality`
    - AC-2: `modality` already read from Zustand in ChatPanel.jsx (US_028) — no new ChatPanel changes needed
    - AC-3: DisclaimerBanner — persistent, non-dismissible, exact text, amber styles, warning icon, `role="banner"` `aria-live="off"` `z-10`
    - AC-6: Exact text verbatim: "For personal study only. Not a clinical diagnostic tool."
- Edge Cases:
    - Modality value validated to `["text","images","both"]` before Zustand write (OWASP A03)
    - Banner `z-10` — renders above chat/sidebar but below lightbox (`z-50`)
    - Dark mode: `bg-amber-900/30` + `text-amber-200` meets WCAG AA — document contrast ratio in CSS comment
    - Rapid modality toggling: only Zustand state changes, no API call on filter change alone

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | Yes |
| **Figma URL** | N/A |
| **Wireframe Status** | PENDING |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | TODO: Provide wireframe when EP-006 design assets are delivered |
| **Screen Spec** | DisclaimerBanner: `w-full py-1.5 px-4 text-sm text-center flex items-center justify-center gap-2`; ModalityFilter in header right-side |
| **UXR Requirements** | Banner first in DOM tab order; `role="banner"` `aria-live="off"`; ModalityFilter `role="radiogroup"` `aria-label="Retrieval modality"`; buttons `role="radio"` + `aria-checked` |
| **Design Tokens** | Active: `bg-blue-600 text-white`; inactive: `bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300`; banner: `bg-amber-50 dark:bg-amber-900/30 border-b border-amber-300 dark:border-amber-700 text-amber-800 dark:text-amber-200` |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Library | Zustand | ^5.x |

## Task Overview

Create `DisclaimerBanner.jsx` and `ModalityFilter.jsx`, then wire both into `App.jsx`: banner at the very top (before the header, first in DOM), ModalityFilter in the header.

## Dependent Tasks

None.

## Impacted Components

- **CREATE** `frontend/src/components/DisclaimerBanner.jsx`
- **CREATE** `frontend/src/components/ModalityFilter.jsx`
- **MODIFY** `frontend/src/App.jsx` — add DisclaimerBanner + ModalityFilter

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `frontend/src/components/DisclaimerBanner.jsx` | Persistent amber banner with warning icon |
| CREATE | `frontend/src/components/ModalityFilter.jsx` | Segmented radio control for modality |
| MODIFY | `frontend/src/App.jsx` | DisclaimerBanner at top, ModalityFilter in header |

## Implementation Checklist

- [ ] `DisclaimerBanner.jsx`: `role="banner"` `aria-live="off"` `z-10`; exact text AC-6; no close button; warning icon (⚠)
- [ ] `ModalityFilter.jsx`: `role="radiogroup"` `aria-label="Retrieval modality"`; three buttons with `role="radio"` + `aria-checked`; validates value before Zustand write
- [ ] `App.jsx`: DisclaimerBanner before `<header>` (first in DOM)
- [ ] `App.jsx`: ModalityFilter rendered in header row (right-aligned)
