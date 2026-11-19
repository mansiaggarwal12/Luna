import React from 'react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { ErrorBoundary } from '../components/ErrorBoundary';

// Component that intentionally throws on render
const ProblematicComponent: React.FC<{ shouldThrow?: boolean }> = ({ shouldThrow = true }) => {
  if (shouldThrow) {
    throw new Error('Simulated uncaught render failure');
  }
  return <div>Healthy Child Content</div>;
};

describe('ErrorBoundary', () => {
  // Suppress console.error output during deliberate error tests
  const originalError = console.error;
  beforeEach(() => {
    console.error = vi.fn();
  });
  afterEach(() => {
    console.error = originalError;
  });

  it('renders normal children when no error occurs', () => {
    render(
      <ErrorBoundary>
        <ProblematicComponent shouldThrow={false} />
      </ErrorBoundary>
    );

    expect(screen.getByText('Healthy Child Content')).toBeInTheDocument();
  });

  it('catches render error and displays safe recovery card', () => {
    render(
      <ErrorBoundary>
        <ProblematicComponent shouldThrow={true} />
      </ErrorBoundary>
    );

    // Verify recovery message
    expect(
      screen.getByText('Something went wrong while displaying this page')
    ).toBeInTheDocument();
    expect(
      screen.getByText(/An unexpected interface error occurred\. Please try reloading the application\./i)
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Reload Application/i })).toBeInTheDocument();

    // Verify stack trace or technical error details are strictly masked from the user
    expect(screen.queryByText(/Simulated uncaught render failure/i)).not.toBeInTheDocument();
  });
});
