/**
 * DarkModeToggle.test.jsx — Unit tests for DarkModeToggle (US_033, AC-3, AC-4, AC-5).
 *
 * Tests:
 *   1.  Renders Moon icon in light mode with correct aria-label
 *   2.  Renders Sun icon when document starts in dark mode
 *   3.  Clicking adds "dark" class to <html>
 *   4.  Clicking sets localStorage["theme"] to "dark"
 *   5.  Clicking again removes "dark" class from <html>
 *   6.  Clicking again sets localStorage["theme"] to "light"
 *   7.  Icon switches from Moon to Sun after first click
 *   8.  localStorage failure is silent — dark class still applied (AC-5 edge case)
 */

import React from 'react';
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import DarkModeToggle from '@/components/DarkModeToggle';

beforeEach(() => {
  document.documentElement.classList.remove('dark');
  localStorage.clear();
});

afterEach(() => {
  document.documentElement.classList.remove('dark');
  vi.restoreAllMocks();
});

describe('DarkModeToggle', () => {
  it('1. renders Moon icon in light mode with aria-label "Switch to dark mode"', () => {
    render(<DarkModeToggle />);
    const btn = screen.getByRole('button', { name: /switch to dark mode/i });
    expect(btn).toBeDefined();
    // Moon SVG is rendered (lucide Moon has a specific path; just check aria-label is correct)
    expect(btn.getAttribute('aria-label')).toBe('Switch to dark mode');
  });

  it('2. renders Sun icon when document starts in dark mode', () => {
    document.documentElement.classList.add('dark');
    render(<DarkModeToggle />);
    const btn = screen.getByRole('button', { name: /switch to light mode/i });
    expect(btn.getAttribute('aria-label')).toBe('Switch to light mode');
  });

  it('3. clicking adds "dark" class to <html>', () => {
    render(<DarkModeToggle />);
    fireEvent.click(screen.getByRole('button', { name: /switch to dark mode/i }));
    expect(document.documentElement.classList.contains('dark')).toBe(true);
  });

  it('4. clicking sets localStorage["theme"] to "dark"', () => {
    render(<DarkModeToggle />);
    fireEvent.click(screen.getByRole('button'));
    expect(localStorage.getItem('theme')).toBe('dark');
  });

  it('5. clicking again removes "dark" class from <html>', () => {
    render(<DarkModeToggle />);
    const btn = screen.getByRole('button');
    fireEvent.click(btn); // → dark
    fireEvent.click(btn); // → light
    expect(document.documentElement.classList.contains('dark')).toBe(false);
  });

  it('6. clicking again sets localStorage["theme"] to "light"', () => {
    render(<DarkModeToggle />);
    const btn = screen.getByRole('button');
    fireEvent.click(btn); // → dark
    fireEvent.click(btn); // → light
    expect(localStorage.getItem('theme')).toBe('light');
  });

  it('7. icon switches from Moon to Sun after first click', () => {
    render(<DarkModeToggle />);
    const btn = screen.getByRole('button');
    // Before click: aria-label is "Switch to dark mode"
    expect(btn.getAttribute('aria-label')).toBe('Switch to dark mode');
    fireEvent.click(btn);
    // After click: aria-label is "Switch to light mode" (Sun icon shown)
    expect(btn.getAttribute('aria-label')).toBe('Switch to light mode');
  });

  it('8. localStorage failure is silent — dark class still applied', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('QuotaExceededError');
    });
    render(<DarkModeToggle />);
    // Click should NOT throw
    expect(() => {
      fireEvent.click(screen.getByRole('button', { name: /switch to dark mode/i }));
    }).not.toThrow();
    // Dark class still applied in-session
    expect(document.documentElement.classList.contains('dark')).toBe(true);
  });
});
