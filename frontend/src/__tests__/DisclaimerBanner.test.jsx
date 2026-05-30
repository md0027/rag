/**
 * DisclaimerBanner.test.jsx — Unit tests for DisclaimerBanner (US_030, AC-3, AC-6).
 *
 * Tests:
 *   1. Renders exact verbatim disclaimer text (AC-6)
 *   2. Has role="banner"
 *   3. Has aria-live="off"
 *   4. No close/dismiss button rendered (AC-3)
 *   5. Warning icon has aria-hidden="true"
 *   6. Banner has amber Tailwind background class
 */

import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import DisclaimerBanner from '@/components/DisclaimerBanner';

const DISCLAIMER_TEXT = 'For personal study only. Not a clinical diagnostic tool.';

describe('DisclaimerBanner', () => {
  it('renders the exact verbatim disclaimer text (AC-6)', () => {
    render(<DisclaimerBanner />);
    expect(screen.getByText(DISCLAIMER_TEXT)).toBeInTheDocument();
  });

  it('has role="banner"', () => {
    render(<DisclaimerBanner />);
    expect(screen.getByRole('banner')).toBeInTheDocument();
  });

  it('has aria-live="off"', () => {
    render(<DisclaimerBanner />);
    expect(screen.getByRole('banner')).toHaveAttribute('aria-live', 'off');
  });

  it('renders no close or dismiss button (AC-3 — non-dismissible)', () => {
    render(<DisclaimerBanner />);
    expect(screen.queryByRole('button')).toBeNull();
  });

  it('warning icon element has aria-hidden="true"', () => {
    const { container } = render(<DisclaimerBanner />);
    const icon = container.querySelector('[aria-hidden="true"]');
    expect(icon).not.toBeNull();
  });

  it('banner element has amber background class', () => {
    render(<DisclaimerBanner />);
    const banner = screen.getByRole('banner');
    expect(banner.className).toContain('bg-amber-50');
  });
});
