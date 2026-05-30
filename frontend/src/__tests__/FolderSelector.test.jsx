/**
 * FolderSelector.test.jsx — Unit tests for FolderSelector (US_031, AC-3, AC-4).
 *
 * Tests:
 *   1.  Renders empty state when folders=[]
 *   2.  Select All button is disabled when folders is empty
 *   3.  Renders a checkbox for each folder
 *   4.  Each checkbox has an associated visible label
 *   5.  Select All adds all folders to Zustand selectedFolders
 *   6.  Deselect All is disabled when nothing is selected
 *   7.  Deselect All clears selectedFolders in Zustand
 *   8.  Toggling a checkbox adds the folder to selectedFolders
 *   9.  Unchecking a checkbox removes the folder from selectedFolders
 *  10.  Pre-seeded selectedFolders are reflected as checked checkboxes
 */

import React from 'react';
import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import FolderSelector from '@/components/FolderSelector';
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

const FOLDERS = ['alpha', 'beta', 'gamma'];

describe('FolderSelector', () => {
  it('1. renders empty state when folders=[]', () => {
    render(<FolderSelector folders={[]} />);
    expect(screen.getByText('No folders available.')).toBeDefined();
  });

  it('2. Select All button is disabled when folders is empty', () => {
    render(<FolderSelector folders={[]} />);
    const selectAll = screen.getByRole('button', { name: /select all folders/i });
    expect(selectAll.disabled).toBe(true);
  });

  it('3. renders a checkbox for each folder', () => {
    render(<FolderSelector folders={FOLDERS} />);
    const checkboxes = screen.getAllByRole('checkbox');
    expect(checkboxes).toHaveLength(FOLDERS.length);
  });

  it('4. each checkbox has an associated visible label', () => {
    render(<FolderSelector folders={FOLDERS} />);
    for (const name of FOLDERS) {
      expect(screen.getByLabelText(name)).toBeDefined();
    }
  });

  it('5. Select All adds all folders to Zustand selectedFolders', () => {
    render(<FolderSelector folders={FOLDERS} />);
    fireEvent.click(screen.getByRole('button', { name: /select all folders/i }));
    expect(useAppStore.getState().selectedFolders).toEqual(FOLDERS);
  });

  it('6. Deselect All is disabled when nothing is selected', () => {
    render(<FolderSelector folders={FOLDERS} />);
    const deselectAll = screen.getByRole('button', { name: /deselect all folders/i });
    expect(deselectAll.disabled).toBe(true);
  });

  it('7. Deselect All clears selectedFolders in Zustand', () => {
    useAppStore.setState({ selectedFolders: ['alpha', 'beta'] });
    render(<FolderSelector folders={FOLDERS} />);
    fireEvent.click(screen.getByRole('button', { name: /deselect all folders/i }));
    expect(useAppStore.getState().selectedFolders).toEqual([]);
  });

  it('8. toggling a checkbox adds the folder to selectedFolders', () => {
    render(<FolderSelector folders={FOLDERS} />);
    fireEvent.click(screen.getByLabelText('alpha'));
    expect(useAppStore.getState().selectedFolders).toContain('alpha');
  });

  it('9. unchecking a checkbox removes the folder from selectedFolders', () => {
    useAppStore.setState({ selectedFolders: ['alpha'] });
    render(<FolderSelector folders={FOLDERS} />);
    fireEvent.click(screen.getByLabelText('alpha'));
    expect(useAppStore.getState().selectedFolders).not.toContain('alpha');
  });

  it('10. pre-seeded selectedFolders are reflected as checked checkboxes', () => {
    useAppStore.setState({ selectedFolders: ['beta'] });
    render(<FolderSelector folders={FOLDERS} />);
    const betaCheckbox = screen.getByLabelText('beta');
    const alphaCheckbox = screen.getByLabelText('alpha');
    expect(betaCheckbox.checked).toBe(true);
    expect(alphaCheckbox.checked).toBe(false);
  });
});
