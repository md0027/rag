/**
 * DarkModeToggle.jsx — Icon button that toggles dark/light mode (US_033, AC-3, AC-4, AC-5).
 *
 * On mount, reads the current state from `document.documentElement.classList` (which was
 * already set by the FOUC-prevention script in index.html before React loaded).
 *
 * On click:
 *   1. Adds or removes the `dark` class on <html> → activates Tailwind dark: variants globally.
 *   2. Persists the preference to localStorage["theme"] ("dark" | "light").
 *      localStorage write is wrapped in try/catch (silent failure in private browsing / quota exceeded).
 *
 * Icons:
 *   - Light mode (default): Moon icon → clicking switches to dark
 *   - Dark mode: Sun icon → clicking switches to light
 *
 * Accessibility:
 *   - Dynamic aria-label: "Switch to dark mode" | "Switch to light mode"
 *   - Keyboard-focusable button with visible focus ring
 */

import React, { useState } from 'react';
import { Moon, Sun } from 'lucide-react';
import { cn } from '@/lib/utils';

export default function DarkModeToggle() {
  // Initialise from the real DOM state (set by the inline script in index.html)
  const [isDark, setIsDark] = useState(
    () => document.documentElement.classList.contains('dark'),
  );

  function toggle() {
    const next = !isDark;
    setIsDark(next);

    if (next) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }

    // Persist preference — silent fail in private browsing or when quota is exceeded (AC-5 edge case)
    try {
      localStorage.setItem('theme', next ? 'dark' : 'light');
    } catch {
      // Intentionally empty: preference not persisted but theme still applied in-session
    }
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
      className={cn(
        'rounded-full p-2',
        'text-gray-600 dark:text-gray-300',
        'hover:bg-gray-100 dark:hover:bg-gray-700',
        'focus:outline-none focus:ring-2 focus:ring-blue-400',
        'transition-colors',
      )}
    >
      {isDark ? (
        <Sun aria-hidden="true" className="w-5 h-5" />
      ) : (
        <Moon aria-hidden="true" className="w-5 h-5" />
      )}
    </button>
  );
}
