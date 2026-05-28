import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import Placeholder from '../components/Placeholder.jsx';

// TC-004
describe('Placeholder', () => {
  it('renders with the default label', () => {
    render(<Placeholder />);
    expect(screen.getByText(/Component — not yet implemented/i)).toBeInTheDocument();
  });

  // TC-005
  it('renders with a custom label', () => {
    render(<Placeholder label="ChatPanel" />);
    expect(screen.getByText(/ChatPanel — not yet implemented/i)).toBeInTheDocument();
  });
});
