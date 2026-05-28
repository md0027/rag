import React from 'react';

/**
 * Placeholder component — replaced by real components in EP-006 (US_027–US_033).
 */
export default function Placeholder({ label = 'Component' }) {
  return (
    <div className="rounded border border-dashed border-gray-300 p-4 text-sm text-gray-400">
      {label} — not yet implemented
    </div>
  );
}
