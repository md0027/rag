/**
 * CitationBadge.test.jsx — Unit tests for CitationBadge (US_028, AC-3).
 *
 * Tests:
 *   1. Renders label text
 *   2. Renders with `title` attribute equal to full citation string
 *   3. Calls onClick when clicked
 *   4. Has amber colour class in className
 */

import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import CitationBadge from '@/components/CitationBadge';

describe('CitationBadge', () => {
  const citation = 'chest/pa_view.pdf, page 3';
  const label = 'chest/pa_view.pdf';
  const handleClick = vi.fn();

  it('renders label text', () => {
    render(<CitationBadge label={label} citation={citation} onClick={handleClick} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it('renders with title attribute equal to full citation', () => {
    render(<CitationBadge label={label} citation={citation} onClick={handleClick} />);
    expect(screen.getByTitle(citation)).toBeInTheDocument();
  });

  it('calls onClick when clicked', () => {
    const spy = vi.fn();
    render(<CitationBadge label={label} citation={citation} onClick={spy} />);
    fireEvent.click(screen.getByRole('button'));
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it('renders with amber colour class', () => {
    render(<CitationBadge label={label} citation={citation} onClick={handleClick} />);
    const btn = screen.getByRole('button');
    expect(btn.className).toContain('bg-amber-200');
  });
});
