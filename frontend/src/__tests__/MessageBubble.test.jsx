/**
 * MessageBubble.test.jsx — Unit tests for MessageBubble (US_028, AC-1, AC-3).
 *
 * Tests:
 *   1. Renders plain text (no citations)
 *   2. User message has right-align class
 *   3. Assistant message has left-align class
 *   4. Page citation [file, page N] → CitationBadge rendered
 *   5. Section citation [file, section "X"] → CitationBadge rendered
 *   6. No citation markers → no badges, no errors
 *   7. Streaming cursor present when isStreaming=true
 *   8. No streaming cursor when isStreaming=false
 *   9. Badge click dispatches setActiveCitation to Zustand
 *  10. Multiple citation markers → multiple badges
 */

import React from 'react';
import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import MessageBubble from '@/components/MessageBubble';
import { useAppStore } from '@/store/appStore';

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
});

function makeMsg(overrides = {}) {
  return { id: 1, role: 'assistant', text: '', isStreaming: false, ...overrides };
}

describe('MessageBubble', () => {
  it('renders plain text with no citations', () => {
    render(<MessageBubble message={makeMsg({ text: 'Hello world' })} />);
    expect(screen.getByText('Hello world')).toBeInTheDocument();
    expect(screen.queryAllByRole('button')).toHaveLength(0);
  });

  it('user message has justify-end class', () => {
    const { container } = render(
      <MessageBubble message={makeMsg({ role: 'user', text: 'Hi' })} />,
    );
    // The outermost div should contain justify-end
    expect(container.firstChild.className).toContain('justify-end');
  });

  it('assistant message has justify-start class', () => {
    const { container } = render(
      <MessageBubble message={makeMsg({ role: 'assistant', text: 'Hi' })} />,
    );
    expect(container.firstChild.className).toContain('justify-start');
  });

  it('renders CitationBadge for page citation [file, page 3]', () => {
    render(
      <MessageBubble
        message={makeMsg({ text: 'See [chest/pa.pdf, page 3] for details.' })}
      />,
    );
    expect(screen.getByRole('button')).toBeInTheDocument();
    expect(screen.getByTitle('chest/pa.pdf, page 3')).toBeInTheDocument();
  });

  it('renders CitationBadge for section citation [file, section "Intro"]', () => {
    render(
      <MessageBubble
        message={makeMsg({ text: 'Ref [mri/brain.pdf, section "Intro"].' })}
      />,
    );
    expect(screen.getByRole('button')).toBeInTheDocument();
    expect(screen.getByTitle('mri/brain.pdf, section "Intro"')).toBeInTheDocument();
  });

  it('no citation markers → no badge buttons rendered', () => {
    render(<MessageBubble message={makeMsg({ text: 'Plain answer, no sources.' })} />);
    expect(screen.queryAllByRole('button')).toHaveLength(0);
  });

  it('shows streaming cursor when isStreaming=true', () => {
    const { container } = render(
      <MessageBubble message={makeMsg({ isStreaming: true, text: 'Typing…' })} />,
    );
    const cursor = container.querySelector('.animate-pulse');
    expect(cursor).not.toBeNull();
  });

  it('no streaming cursor when isStreaming=false', () => {
    const { container } = render(
      <MessageBubble message={makeMsg({ isStreaming: false, text: 'Done.' })} />,
    );
    expect(container.querySelector('.animate-pulse')).toBeNull();
  });

  it('badge click dispatches activeCitation to Zustand store', () => {
    render(
      <MessageBubble
        message={makeMsg({ text: 'See [report/ct.pdf, page 7] here.' })}
      />,
    );
    fireEvent.click(screen.getByRole('button'));
    expect(useAppStore.getState().activeCitation).toBe('report/ct.pdf, page 7');
  });

  it('renders multiple badges for multiple citations', () => {
    render(
      <MessageBubble
        message={makeMsg({
          text: 'See [a/b.pdf, page 1] and [c/d.pdf, page 2] for details.',
        })}
      />,
    );
    expect(screen.getAllByRole('button')).toHaveLength(2);
  });
});
