/**
 * ChatPanel.test.jsx — Unit tests for ChatPanel (US_028, AC-1 through AC-6).
 *
 * Strategy:
 *   - `postStream` is mocked via vi.mock('@/api/client') so no real fetch occurs.
 *   - Zustand store is reset before each test.
 *   - Each streaming scenario drives the mock async generator to yield tokens,
 *     '[DONE]', or throw an error.
 *
 * Tests:
 *   1.  Empty placeholder shown when no messages
 *   2.  Existing messages from store are rendered
 *   3.  Send button disabled when input is empty
 *   4.  Send button enabled when input has content
 *   5.  Submit via Enter key: postStream called, input cleared
 *   6.  Shift+Enter does NOT submit
 *   7.  User message appended to store on submit
 *   8.  Streaming bubble visible during stream
 *   9.  [DONE] commits assistant message to store
 *   10. Stream error renders error bubble
 *   11. Send button disabled while streaming
 *   12. Send button re-enabled after stream ends
 */

import React from 'react';
import {
  describe,
  it,
  expect,
  vi,
  beforeEach,
  afterEach,
} from 'vitest';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import { useAppStore } from '@/store/appStore';

// ── Mock @/api/client ─────────────────────────────────────────────────────────

// We use vi.mock with a factory; postStreamMock is exported so tests can configure it.
let postStreamImpl = async function* () {};

vi.mock('@/api/client', () => ({
  postStream: (...args) => postStreamImpl(...args),
  createEventSource: vi.fn(),
  BASE_URL: 'http://localhost:8000',
}));

// Static import — vi.mock hoisting ensures mock is in place before this import resolves
import ChatPanel from '@/components/ChatPanel';

// ── Store reset ───────────────────────────────────────────────────────────────

const initialState = {
  messages: [],
  activeProvider: 'claude',
  selectedFolders: [],
  ingestionProgress: {},
  modality: 'both',
  activeCitation: null,
};

beforeEach(() => {
  useAppStore.setState(initialState);
  postStreamImpl = async function* () {};
});

afterEach(() => {
  vi.clearAllMocks();
});

// ── Helper: make postStream yield given tokens then [DONE] ────────────────────

function mockStream(...tokens) {
  postStreamImpl = async function* () {
    for (const t of tokens) {
      yield t;
    }
    yield '[DONE]';
  };
}

function mockStreamError(message = 'Network error') {
  postStreamImpl = async function* () {
    throw new Error(message);
  };
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('ChatPanel', () => {
  it('shows empty placeholder when no messages in store', () => {
    render(<ChatPanel />);
    expect(screen.getByText(/ask a radiology question/i)).toBeInTheDocument();
  });

  it('renders existing messages from the store', () => {
    useAppStore.setState({
      messages: [
        { id: 1, role: 'user', text: 'What is PE?', isStreaming: false },
        { id: 2, role: 'assistant', text: 'PE is pulmonary embolism.', isStreaming: false },
      ],
    });
    render(<ChatPanel />);
    expect(screen.getByText('What is PE?')).toBeInTheDocument();
    expect(screen.getByText(/pulmonary embolism/i)).toBeInTheDocument();
  });

  it('send button is disabled when input is empty', () => {
    render(<ChatPanel />);
    const btn = screen.getByRole('button', { name: /send message/i });
    expect(btn).toBeDisabled();
  });

  it('send button is enabled when input has text', () => {
    render(<ChatPanel />);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'What is PE?' } });
    const btn = screen.getByRole('button', { name: /send message/i });
    expect(btn).not.toBeDisabled();
  });

  it('Enter key triggers postStream and clears textarea', async () => {
    mockStream('Hello');
    const streamSpy = vi.fn(postStreamImpl);
    postStreamImpl = streamSpy;

    render(<ChatPanel />);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'What is PE?' } });
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });

    await waitFor(() => expect(textarea.value).toBe(''));
    expect(streamSpy).toHaveBeenCalledTimes(1);
  });

  it('Shift+Enter does NOT submit', async () => {
    const streamSpy = vi.fn();
    postStreamImpl = streamSpy;

    render(<ChatPanel />);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'Hello' } });
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: true });

    // Give time for any async effects
    await new Promise((r) => setTimeout(r, 50));
    expect(streamSpy).not.toHaveBeenCalled();
    expect(textarea.value).toBe('Hello');
  });

  it('user message is appended to the store on submit', async () => {
    mockStream('[DONE]');
    render(<ChatPanel />);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'CT findings?' } });
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });

    await waitFor(() => {
      const { messages } = useAppStore.getState();
      expect(messages.some((m) => m.role === 'user' && m.text === 'CT findings?')).toBe(true);
    });
  });

  it('streaming bubble is visible during stream', async () => {
    // Slow stream: yield one token then pause
    let resolveStream;
    postStreamImpl = async function* () {
      yield 'Partial';
      await new Promise((r) => { resolveStream = r; });
      yield '[DONE]';
    };

    render(<ChatPanel />);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'Test?' } });
    await act(async () => {
      fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });
    });

    // At least one message bubble should be visible with streaming text
    await waitFor(() => expect(screen.getByText('Partial')).toBeInTheDocument());

    // Resolve to clean up
    resolveStream();
  });

  it('[DONE] commits assistant message to store', async () => {
    mockStream('The', ' answer', ' is', ' yes.');

    render(<ChatPanel />);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'Confirm?' } });
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });

    await waitFor(() => {
      const { messages } = useAppStore.getState();
      const assistantMsgs = messages.filter((m) => m.role === 'assistant');
      expect(assistantMsgs).toHaveLength(1);
      expect(assistantMsgs[0].text).toBe('The answer is yes.');
    });
  });

  it('stream error renders error bubble with correct text', async () => {
    mockStreamError('Network failure');

    render(<ChatPanel />);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'Will fail?' } });
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });

    await waitFor(() =>
      expect(
        screen.getByText(/answer could not be retrieved/i),
      ).toBeInTheDocument(),
    );
  });

  it('send button is disabled while streaming', async () => {
    let resolveStream;
    postStreamImpl = async function* () {
      await new Promise((r) => { resolveStream = r; });
      yield '[DONE]';
    };

    render(<ChatPanel />);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'Streaming test' } });
    await act(async () => {
      fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });
    });

    // Button should be disabled during stream
    await waitFor(() =>
      expect(
        screen.getByRole('button', { name: /generating/i }),
      ).toBeDisabled(),
    );

    resolveStream();
  });

  it('send button re-enabled after stream completes', async () => {
    mockStream('Done!');

    render(<ChatPanel />);
    const textarea = screen.getByRole('textbox');
    fireEvent.change(textarea, { target: { value: 'Complete?' } });
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });

    // After stream ends, textarea gets input again and button enables
    await waitFor(() =>
      expect(
        screen.queryByRole('button', { name: /generating/i }),
      ).toBeNull(),
    );
    fireEvent.change(textarea, { target: { value: 'New question' } });
    expect(screen.getByRole('button', { name: /send message/i })).not.toBeDisabled();
  });
});
