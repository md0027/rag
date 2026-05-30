/**
 * ProviderSelector.test.jsx — Unit tests for ProviderSelector (US_033, AC-1, AC-2, AC-6).
 *
 * Tests:
 *   1.  Renders all three provider options with correct labels
 *   2.  Pre-selects the current activeProvider from Zustand
 *   3.  Changing selection updates Zustand activeProvider
 *   4.  Has aria-label "AI provider selection"
 *   5.  Ignores invalid option values (allow-list guard — OWASP A03)
 *   6.  Resets to 'claude' when activeProvider is an invalid string
 *   7.  select.value reflects the Zustand provider after change
 */

import React from 'react';
import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import ProviderSelector from '@/components/ProviderSelector';
import { useAppStore } from '@/store/appStore';

const INITIAL_STATE = {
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
  useAppStore.setState({ ...INITIAL_STATE });
});

describe('ProviderSelector', () => {
  it('1. renders all three provider options with correct labels', () => {
    render(<ProviderSelector />);
    const options = screen.getAllByRole('option');
    const labels = options.map((o) => o.textContent);
    expect(labels).toContain('Claude (Anthropic)');
    expect(labels).toContain('Ollama (Local)');
    expect(labels).toContain('Gemini (Google)');
    expect(options).toHaveLength(3);
  });

  it('2. pre-selects the current activeProvider from Zustand', () => {
    useAppStore.setState({ activeProvider: 'ollama' });
    render(<ProviderSelector />);
    const select = screen.getByRole('combobox');
    expect(select.value).toBe('ollama');
  });

  it('3. changing selection updates Zustand activeProvider', () => {
    render(<ProviderSelector />);
    const select = screen.getByRole('combobox');
    fireEvent.change(select, { target: { value: 'gemini' } });
    expect(useAppStore.getState().activeProvider).toBe('gemini');
  });

  it('4. has aria-label "AI provider selection"', () => {
    render(<ProviderSelector />);
    expect(screen.getByRole('combobox', { name: /AI provider selection/i })).toBeDefined();
  });

  it('5. ignores invalid option values (allow-list guard)', () => {
    render(<ProviderSelector />);
    const select = screen.getByRole('combobox');
    // Attempt to set a value outside the allow-list
    fireEvent.change(select, { target: { value: 'malicious-provider' } });
    // Zustand should NOT have been updated
    expect(useAppStore.getState().activeProvider).toBe('claude');
  });

  it('6. resets to "claude" when activeProvider is an invalid string', async () => {
    useAppStore.setState({ activeProvider: 'unknown-provider' });
    render(<ProviderSelector />);
    // useEffect fires after mount → resets to 'claude'
    await waitFor(() => {
      expect(useAppStore.getState().activeProvider).toBe('claude');
    });
  });

  it('7. select.value reflects the Zustand provider after change', () => {
    render(<ProviderSelector />);
    const select = screen.getByRole('combobox');
    fireEvent.change(select, { target: { value: 'ollama' } });
    // Re-render is synchronous via Zustand; select.value should reflect 'ollama'
    expect(select.value).toBe('ollama');
  });
});
