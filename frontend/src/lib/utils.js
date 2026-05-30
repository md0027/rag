/**
 * utils.js — Tailwind class merging utility (shadcn/ui pattern, US_027 AC-3).
 *
 * Re-exports the `cn()` helper used by all shadcn/ui components to merge
 * Tailwind classes without conflicts.  Uses `clsx` for conditional class
 * composition and `tailwind-merge` to eliminate redundant Tailwind utilities.
 *
 * Usage:
 *   import { cn } from '@/lib/utils';
 *   <div className={cn('px-4', isActive && 'bg-blue-500', className)} />
 */

import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

/**
 * Merge Tailwind CSS class strings, resolving conflicts via tailwind-merge.
 *
 * @param {...(string|undefined|null|false|Record<string,boolean>)} inputs
 * @returns {string} Merged class string.
 */
export function cn(...inputs) {
  return twMerge(clsx(inputs));
}
