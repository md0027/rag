/**
 * ImageViewer.test.jsx — Unit tests for ImageViewer lightbox (US_029, AC-3, AC-4).
 *
 * Tests:
 *   1.  Renders image with correct src and alt
 *   2.  Renders × close button
 *   3.  Esc key calls onClose
 *   4.  × button click calls onClose
 *   5.  Backdrop click calls onClose
 *   6.  Click ON image does NOT call onClose
 *   7.  Auto-focuses close button on mount
 *   8.  Tab key trapped (focus stays on close button)
 *   9.  popstate event calls onClose
 *  10.  Has role="dialog" and aria-modal="true"
 */

import React from 'react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ImageViewer from '@/components/ImageViewer';

const IMAGE_URL = 'http://localhost:8000/static/img/ct_scan.png';
const FILE_NAME = 'ct_scan.png';

describe('ImageViewer', () => {
  let onClose;

  beforeEach(() => {
    onClose = vi.fn();
    // Stub history.pushState so tests don't pollute jsdom history
    vi.spyOn(window.history, 'pushState').mockImplementation(() => {});
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders image with correct src and alt', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    const img = screen.getByRole('img', { name: FILE_NAME });
    expect(img).toHaveAttribute('src', IMAGE_URL);
    expect(img).toHaveAttribute('alt', FILE_NAME);
  });

  it('renders × close button', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    expect(screen.getByRole('button', { name: /close image viewer/i })).toBeInTheDocument();
  });

  it('Esc key calls onClose', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    const overlay = screen.getByRole('dialog');
    fireEvent.keyDown(overlay, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('× button click calls onClose', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    fireEvent.click(screen.getByRole('button', { name: /close image viewer/i }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('backdrop click calls onClose', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    const overlay = screen.getByRole('dialog');
    // Simulate clicking the overlay itself (target === currentTarget)
    fireEvent.click(overlay, { target: overlay });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('click on image itself does NOT call onClose', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    const img = screen.getByRole('img', { name: FILE_NAME });
    fireEvent.click(img);
    expect(onClose).not.toHaveBeenCalled();
  });

  it('auto-focuses close button on mount', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    const closeBtn = screen.getByRole('button', { name: /close image viewer/i });
    expect(document.activeElement).toBe(closeBtn);
  });

  it('Tab key is trapped — focus stays on close button', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    const overlay = screen.getByRole('dialog');
    const closeBtn = screen.getByRole('button', { name: /close image viewer/i });
    fireEvent.keyDown(overlay, { key: 'Tab' });
    // Tab should have been prevented; focus must remain on close button
    expect(document.activeElement).toBe(closeBtn);
  });

  it('popstate event calls onClose', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    window.dispatchEvent(new PopStateEvent('popstate'));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('has role="dialog" and aria-modal="true"', () => {
    render(<ImageViewer imageUrl={IMAGE_URL} fileName={FILE_NAME} onClose={onClose} />);
    const dialog = screen.getByRole('dialog');
    expect(dialog).toHaveAttribute('aria-modal', 'true');
  });
});
