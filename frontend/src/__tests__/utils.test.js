/**
 * utils.test.js — Unit tests for cn() utility (US_027, AC-3).
 *
 * Coverage:
 *   TS-UT-001  Merges plain class strings
 *   TS-UT-002  Handles conditional (falsy) classes
 *   TS-UT-003  Resolves Tailwind utility conflicts (last wins)
 *   TS-UT-004  Handles undefined/null inputs gracefully
 */

import { describe, it, expect } from 'vitest';
import { cn } from '@/lib/utils';

describe('cn() utility', () => {
  // TS-UT-001
  it('merges plain class strings', () => {
    expect(cn('px-4', 'py-2')).toBe('px-4 py-2');
  });

  // TS-UT-002
  it('omits falsy conditional classes', () => {
    expect(cn('base', false && 'skip', null, undefined)).toBe('base');
  });

  // TS-UT-003
  it('resolves Tailwind utility conflicts — last value wins', () => {
    // tailwind-merge keeps the last padding utility
    expect(cn('px-2', 'px-4')).toBe('px-4');
  });

  // TS-UT-004
  it('handles undefined and null inputs without throwing', () => {
    expect(cn(undefined, null, 'block')).toBe('block');
  });

  it('returns empty string for no inputs', () => {
    expect(cn()).toBe('');
  });

  it('handles object conditional syntax from clsx', () => {
    expect(cn({ 'text-red-500': true, 'text-blue-500': false })).toBe('text-red-500');
  });
});
