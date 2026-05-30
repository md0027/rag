/**
 * CitationBadge.jsx — Inline citation pill rendered inside MessageBubble (US_028, AC-3).
 *
 * Props:
 *   label     {string}   Short display label (folder/filename portion of the citation).
 *   citation  {string}   Full citation string, shown as tooltip via `title` attribute.
 *   onClick   {Function} Called when the badge is clicked; parent dispatches to Zustand.
 *
 * Accessibility: `title` attribute exposes the full citation for screen readers.
 * Colour: amber pill per the EP-006 design spec.
 */

import React from 'react';

export default function CitationBadge({ label, citation, onClick }) {
  return (
    <button
      type="button"
      title={citation}
      aria-label={`Citation: ${citation}`}
      onClick={onClick}
      className="
        inline-flex items-center
        bg-amber-200 dark:bg-amber-700
        text-amber-900 dark:text-amber-100
        text-xs font-medium
        rounded-full px-2 py-0.5
        mx-0.5 cursor-pointer
        hover:bg-amber-300 dark:hover:bg-amber-600
        focus:outline-none focus:ring-2 focus:ring-amber-400
        transition-colors
      "
    >
      {label}
    </button>
  );
}
