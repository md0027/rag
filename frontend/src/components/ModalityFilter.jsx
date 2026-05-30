/**
 * ModalityFilter.jsx — Segmented radio control for retrieval modality (US_030, AC-1, AC-2).
 *
 * AC-1: Three mutually exclusive options — "Text only" ("text"), "Images only" ("images"),
 *       "Both" ("both"); initial selection reflects Zustand `modality` (default "both");
 *       selecting any option immediately updates Zustand `modality`.
 * AC-2: The `modality` value is read from Zustand at chat-submit time in ChatPanel.jsx
 *       (US_028) — no extra wiring required here.
 *
 * Accessibility (UX requirements):
 *   - `role="radiogroup"` with `aria-label="Retrieval modality"` on the container.
 *   - Each button has `role="radio"` and `aria-checked` reflecting selection state.
 *
 * Edge cases:
 *   - Value validated to allow-list before Zustand write (OWASP A03 — injection prevention).
 *   - Rapid toggling writes only to Zustand; no API call is triggered on filter change alone.
 *   - Changing modality during an active stream has no effect on that stream
 *     (ChatPanel reads `modality` at submission time, not reactively).
 */

import React, { useCallback } from 'react';
import { useAppStore } from '@/store/appStore';

const MODALITY_OPTIONS = [
  { label: 'Text only', value: 'text' },
  { label: 'Images only', value: 'images' },
  { label: 'Both', value: 'both' },
];

// Allow-list: only these values are permitted (OWASP A03 guard)
const VALID_MODALITIES = new Set(['text', 'images', 'both']);

export default function ModalityFilter() {
  const modality = useAppStore((state) => state.modality);
  const setModality = useAppStore((state) => state.setModality);

  const handleSelect = useCallback(
    (value) => {
      // Validate against allow-list before writing to store (OWASP A03)
      if (!VALID_MODALITIES.has(value)) return;
      setModality(value);
    },
    [setModality],
  );

  return (
    <div
      role="radiogroup"
      aria-label="Retrieval modality"
      className="flex rounded-lg overflow-hidden border border-gray-300 dark:border-gray-600"
    >
      {MODALITY_OPTIONS.map(({ label, value }) => {
        const isActive = modality === value;
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={isActive}
            onClick={() => handleSelect(value)}
            className={`
              px-3 py-1.5 text-sm font-medium
              focus:outline-none focus:ring-2 focus:ring-inset focus:ring-blue-400
              transition-colors
              ${isActive
                ? 'bg-blue-600 text-white'
                : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600'
              }
            `}
          >
            {label}
          </button>
        );
      })}
    </div>
  );
}
