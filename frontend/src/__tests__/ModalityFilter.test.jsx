/**
 * ModalityFilter.test.jsx — Unit tests for ModalityFilter (US_030, AC-1).
 *
 * Tests:
 *   1.  Renders three option labels
 *   2.  "Both" is active by default (initial Zustand modality: "both")
 *   3.  Clicking "Text only" sets modality: "text" in store
 *   4.  Clicking "Images only" sets modality: "images" in store
 *   5.  Clicking "Both" sets modality: "both" in store
 *   6.  Active button has bg-blue-600 class
 *   7.  Inactive buttons do NOT have bg-blue-600 class
 *   8.  Container has role="radiogroup" and aria-label="Retrieval modality"
 *   9.  Each button has role="radio"
 */

import React from 'react';
import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ModalityFilter from '@/components/ModalityFilter';
import { useAppStore } from '@/store/appStore';

const initialState = {
  messages: [],
  activeProvider: 'claude',
  selectedFolders: [],
  ingestionProgress: {},
  modality: 'both',
  activeCitation: null,
  activeSources: [],
  pollingError: false,
};

beforeEach(() => {
  useAppStore.setState(initialState);
});

describe('ModalityFilter', () => {
  it('renders three option labels', () => {
    render(<ModalityFilter />);
    expect(screen.getByText('Text only')).toBeInTheDocument();
    expect(screen.getByText('Images only')).toBeInTheDocument();
    expect(screen.getByText('Both')).toBeInTheDocument();
  });

  it('"Both" button is aria-checked=true by default', () => {
    render(<ModalityFilter />);
    const bothBtn = screen.getByText('Both').closest('[role="radio"]');
    expect(bothBtn).toHaveAttribute('aria-checked', 'true');
  });

  it('clicking "Text only" updates Zustand modality to "text"', () => {
    render(<ModalityFilter />);
    fireEvent.click(screen.getByText('Text only'));
    expect(useAppStore.getState().modality).toBe('text');
  });

  it('clicking "Images only" updates Zustand modality to "images"', () => {
    render(<ModalityFilter />);
    fireEvent.click(screen.getByText('Images only'));
    expect(useAppStore.getState().modality).toBe('images');
  });

  it('clicking "Both" updates Zustand modality to "both"', () => {
    useAppStore.setState({ modality: 'text' });
    render(<ModalityFilter />);
    fireEvent.click(screen.getByText('Both'));
    expect(useAppStore.getState().modality).toBe('both');
  });

  it('active button has bg-blue-600 class', () => {
    render(<ModalityFilter />);
    const bothBtn = screen.getByText('Both').closest('[role="radio"]');
    expect(bothBtn.className).toContain('bg-blue-600');
  });

  it('inactive buttons do NOT have bg-blue-600 class', () => {
    render(<ModalityFilter />);
    const textBtn = screen.getByText('Text only').closest('[role="radio"]');
    const imagesBtn = screen.getByText('Images only').closest('[role="radio"]');
    expect(textBtn.className).not.toContain('bg-blue-600');
    expect(imagesBtn.className).not.toContain('bg-blue-600');
  });

  it('container has role="radiogroup" and aria-label="Retrieval modality"', () => {
    render(<ModalityFilter />);
    const group = screen.getByRole('radiogroup', { name: /retrieval modality/i });
    expect(group).toBeInTheDocument();
  });

  it('each option button has role="radio"', () => {
    render(<ModalityFilter />);
    const radios = screen.getAllByRole('radio');
    expect(radios).toHaveLength(3);
  });
});
