/**
 * ProviderSelector.jsx — Dropdown to select the active AI provider at runtime (US_033, AC-1, AC-2, AC-6).
 *
 * Reads `activeProvider` from Zustand and updates it on change.
 * The next POST /chat request will include the selected provider value (ChatPanel reads it from Zustand).
 *
 * Provider values match the BaseProvider registry keys in EP-005/US_025 (lowercase strings).
 *
 * Note: Uses a styled native <select> element. @radix-ui/react-select is not installed;
 *       a native select provides equivalent accessibility with Tailwind styling.
 *
 * Accessibility:
 *   - aria-label="AI provider selection"
 *   - Each <option> has a descriptive label
 *
 * Security:
 *   - Provider values validated against VALID_PROVIDERS allow-list before updating Zustand (OWASP A03)
 *   - No dangerouslySetInnerHTML
 *
 * Edge cases:
 *   - Unknown activeProvider (invalid string) → useEffect resets to 'claude'
 */

import React, { useEffect } from 'react';
import { useAppStore } from '@/store/appStore';
import { cn } from '@/lib/utils';

const VALID_PROVIDERS = ['claude', 'ollama', 'gemini'];

const PROVIDER_OPTIONS = [
  { value: 'claude', label: 'Claude (Anthropic)' },
  { value: 'ollama', label: 'Ollama (Local)' },
  { value: 'gemini', label: 'Gemini (Google)' },
];

export default function ProviderSelector() {
  const activeProvider = useAppStore((state) => state.activeProvider);
  const setActiveProvider = useAppStore((state) => state.setActiveProvider);

  // ── Guard: reset to 'claude' if Zustand holds an unrecognised provider ────
  useEffect(() => {
    if (!VALID_PROVIDERS.includes(activeProvider)) {
      setActiveProvider('claude');
    }
  }, [activeProvider, setActiveProvider]);

  // Safe fallback for rendering (prevents blank <select> during the reset cycle)
  const safeProvider = VALID_PROVIDERS.includes(activeProvider) ? activeProvider : 'claude';

  function handleChange(e) {
    const value = e.target.value;
    // Allow-list validation (OWASP A03 — reject unexpected values)
    if (!VALID_PROVIDERS.includes(value)) return;
    setActiveProvider(value);
  }

  return (
    <select
      value={safeProvider}
      onChange={handleChange}
      aria-label="AI provider selection"
      className={cn(
        'w-48 rounded-md border border-gray-300 dark:border-gray-600',
        'bg-white dark:bg-gray-800',
        'text-sm text-gray-700 dark:text-gray-200',
        'px-3 py-1.5',
        'focus:outline-none focus:ring-2 focus:ring-blue-400',
        'cursor-pointer',
        'transition-colors',
      )}
    >
      {PROVIDER_OPTIONS.map((opt) => (
        <option key={opt.value} value={opt.value}>
          {opt.label}
        </option>
      ))}
    </select>
  );
}
