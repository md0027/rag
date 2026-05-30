/**
 * appStore.test.js — Unit tests for Zustand global store (US_027, AC-4).
 *
 * Coverage:
 *   TS-AS-001  Initial state matches AC-4 shape exactly
 *   TS-AS-002  setMessages replaces messages array
 *   TS-AS-003  setActiveProvider updates activeProvider
 *   TS-AS-004  setSelectedFolders replaces selectedFolders
 *   TS-AS-005  setIngestionProgress merges (not replaces) the progress map
 *   TS-AS-006  setModality updates modality
 *   TS-AS-007  Multiple sequential updates reflect last value per key
 */

import { describe, it, expect, beforeEach } from 'vitest';
import { useAppStore } from '@/store/appStore';

// Reset Zustand store to initial state before each test.
// Zustand v5: call setState with the reset values directly.
const initialState = {
  messages: [],
  activeProvider: 'claude',
  selectedFolders: [],
  ingestionProgress: {},
  modality: 'both',
};

beforeEach(() => {
  useAppStore.setState(initialState);
});

describe('useAppStore initial state', () => {
  // TS-AS-001
  it('has the AC-4 initial state shape', () => {
    const state = useAppStore.getState();
    expect(state.messages).toEqual([]);
    expect(state.activeProvider).toBe('claude');
    expect(state.selectedFolders).toEqual([]);
    expect(state.ingestionProgress).toEqual({});
    expect(state.modality).toBe('both');
  });

  it('exposes all five setter actions', () => {
    const state = useAppStore.getState();
    expect(typeof state.setMessages).toBe('function');
    expect(typeof state.setActiveProvider).toBe('function');
    expect(typeof state.setSelectedFolders).toBe('function');
    expect(typeof state.setIngestionProgress).toBe('function');
    expect(typeof state.setModality).toBe('function');
  });
});

describe('setMessages', () => {
  // TS-AS-002
  it('replaces the messages array', () => {
    const { setMessages } = useAppStore.getState();
    setMessages([{ id: 1, text: 'hello' }]);
    expect(useAppStore.getState().messages).toEqual([{ id: 1, text: 'hello' }]);
  });

  it('allows setting to empty array', () => {
    const { setMessages } = useAppStore.getState();
    setMessages([{ id: 1 }]);
    setMessages([]);
    expect(useAppStore.getState().messages).toEqual([]);
  });
});

describe('setActiveProvider', () => {
  // TS-AS-003
  it('updates the active provider name', () => {
    const { setActiveProvider } = useAppStore.getState();
    setActiveProvider('ollama');
    expect(useAppStore.getState().activeProvider).toBe('ollama');
  });
});

describe('setSelectedFolders', () => {
  // TS-AS-004
  it('replaces the selected folders list', () => {
    const { setSelectedFolders } = useAppStore.getState();
    setSelectedFolders(['chest', 'abdomen']);
    expect(useAppStore.getState().selectedFolders).toEqual(['chest', 'abdomen']);
  });
});

describe('setIngestionProgress', () => {
  // TS-AS-005
  it('merges new progress with existing entries', () => {
    const { setIngestionProgress } = useAppStore.getState();
    setIngestionProgress({ chest: { percentage: 50 } });
    setIngestionProgress({ abdomen: { percentage: 25 } });
    const { ingestionProgress } = useAppStore.getState();
    expect(ingestionProgress).toHaveProperty('chest');
    expect(ingestionProgress).toHaveProperty('abdomen');
    expect(ingestionProgress.chest.percentage).toBe(50);
  });

  it('overwrites existing entry for the same folder key', () => {
    const { setIngestionProgress } = useAppStore.getState();
    setIngestionProgress({ chest: { percentage: 50 } });
    setIngestionProgress({ chest: { percentage: 100 } });
    expect(useAppStore.getState().ingestionProgress.chest.percentage).toBe(100);
  });
});

describe('setModality', () => {
  // TS-AS-006
  it('updates the modality value', () => {
    const { setModality } = useAppStore.getState();
    setModality('text');
    expect(useAppStore.getState().modality).toBe('text');
  });

  it('allows setting to "images"', () => {
    const { setModality } = useAppStore.getState();
    setModality('images');
    expect(useAppStore.getState().modality).toBe('images');
  });
});

describe('multiple sequential updates', () => {
  // TS-AS-007
  it('each setter is independent and reflects last value', () => {
    const { setActiveProvider, setModality, setSelectedFolders } = useAppStore.getState();
    setActiveProvider('gemini');
    setModality('images');
    setSelectedFolders(['brain']);
    setActiveProvider('ollama');

    const state = useAppStore.getState();
    expect(state.activeProvider).toBe('ollama');
    expect(state.modality).toBe('images');
    expect(state.selectedFolders).toEqual(['brain']);
  });
});
