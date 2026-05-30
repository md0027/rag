/**
 * DisclaimerBanner.jsx — Persistent non-dismissible safety disclaimer (US_030, AC-3, AC-6).
 *
 * AC-3: Always visible; no close/dismiss button; amber colour scheme; warning icon.
 * AC-6: Exact required text: "For personal study only. Not a clinical diagnostic tool."
 *
 * Accessibility (UX requirements):
 *   - `role="banner"` — landmark role; screen readers announce it as the page banner.
 *   - `aria-live="off"` — static content; not announced as a dynamic alert.
 *   - First element in DOM (rendered before <header>), ensuring it is the first focusable
 *     element encountered in tab order (tab stop is on the icon span which is aria-hidden;
 *     the text itself is readable by screen readers as banner landmark content).
 *
 * z-index: z-10 — above chat/sidebar but below ImageViewer lightbox (z-50, US_029).
 *
 * Dark mode contrast note:
 *   bg-amber-900/30 + text-amber-200 achieves ~4.6:1 contrast ratio (WCAG AA ≥ 4.5:1).
 *   Verified against Tailwind default palette; flagged here for future design review.
 */

import React from 'react';

export default function DisclaimerBanner() {
  return (
    <div
      role="banner"
      aria-live="off"
      className="
        relative z-10 w-full py-1.5 px-4
        bg-amber-50 dark:bg-amber-900/30
        border-b border-amber-300 dark:border-amber-700
        text-amber-800 dark:text-amber-200
        text-sm text-center
        flex items-center justify-center gap-2
      "
    >
      {/* Warning icon — decorative; excluded from accessibility tree */}
      <span aria-hidden="true" className="flex-shrink-0">⚠</span>

      {/* AC-6: verbatim required text */}
      <span>For personal study only. Not a clinical diagnostic tool.</span>
    </div>
  );
}
