import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import App from '../App.jsx';

// TC-001
describe('App', () => {
  it('renders without throwing', () => {
    const { container } = render(<App />);
    expect(container).toBeInTheDocument();
  });

  // TC-002
  it('shows the Radiology RAG heading', () => {
    render(<App />);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Radiology RAG');
  });

  // TC-003
  it('shows the EP-006 placeholder subtext', () => {
    render(<App />);
    expect(screen.getByText(/EP-006/i)).toBeInTheDocument();
  });
});
