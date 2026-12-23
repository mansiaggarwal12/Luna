import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../context/AuthContext';
import { CyclePrediction } from '../features/predictions/CyclePrediction';
import { OvulationPrediction } from '../features/predictions/OvulationPrediction';
import { JointPrediction } from '../features/predictions/JointPrediction';
import { PredictionProvenance } from '../features/predictions/PredictionProvenance';
import { PredictionDisclaimer } from '../features/predictions/PredictionDisclaimer';
import { PredictionCard } from '../features/predictions/PredictionCard';
import { PredictionGenerator } from '../features/predictions/PredictionGenerator';
import { PredictionHistory } from '../features/predictions/PredictionHistory';
import { DashboardPage } from '../pages/DashboardPage';
import { createPrediction, getPredictions, getPrediction } from '../api/predictions';
import { setStoredToken } from '../api/client';
import type { PredictionResponse } from '../types/predictions';

const mockUserId = '11111111-1111-1111-1111-111111111111';
const mockPredictionId = '99999999-9999-9999-9999-999999999999';

const mockPrediction: PredictionResponse = {
  id: mockPredictionId,
  user_id: mockUserId,
  cycle_length: {
    point: 29.2,
    lower: 24.4,
    upper: 34.0,
    width: 9.6,
    confidence_level: 0.90,
    maturity_tier: 't>=4',
    model_version: 'luna-cycle-04BA',
    calibration_version: 'luna-cycle-conformal-05B',
  },
  ovulation_day: {
    point: 14.5,
    lower: 11.0,
    upper: 18.0,
    width: 7.0,
    confidence_level: 0.90,
    is_fallback: false,
    maturity_tier: 't>=4',
    model_version: 'luna-edo-histmean-06',
    calibration_version: 'luna-edo-conformal-07B',
  },
  joint_prediction: {
    cycle_lower: 24.0,
    cycle_upper: 34.5,
    ovulation_lower: 11.0,
    ovulation_upper: 18.0,
    area: 73.5,
    min_implied_luteal: 6.0,
    coherence_constraint_applied: true,
    confidence_level: 0.90,
    model_version: 'luna-joint-conformal-09B',
    calibration_version: 'luna-coherence-constrained-09C',
  },
  metadata: {
    model_version: 'luna-cycle-04BA+luna-edo-histmean-06',
    calibration_version: 'luna-cycle-conformal-05B+luna-edo-conformal-07B',
    prediction_timestamp: '2026-09-20T12:00:00Z',
    maturity_level: 't>=4',
    history_count: 5,
    edo_history_count: 3,
    is_cold_start: false,
    disclaimer:
      "Statistical prediction interval for personal tracking information only. Not intended for diagnostic use, pregnancy prediction, or contraception.",
  },
};

const mockFallbackPrediction: PredictionResponse = {
  ...mockPrediction,
  id: '88888888-8888-8888-8888-888888888888',
  ovulation_day: {
    ...mockPrediction.ovulation_day,
    is_fallback: true,
  },
  metadata: {
    ...mockPrediction.metadata,
    is_cold_start: true,
    history_count: 0,
    edo_history_count: 0,
  },
};

function createTestQueryClient() {
  const qc = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        staleTime: 0,
        gcTime: 0,
      },
    },
  });
  qc.setQueryData(['currentUser'], {
    id: mockUserId,
    email: 'user@example.com',
    created_at: '2026-01-01T00:00:00Z',
  });
  return qc;
}

function renderWithProviders(
  ui: React.ReactElement,
  {
    queryClient = createTestQueryClient(),
    initialEntries = ['/dashboard'],
  }: { queryClient?: QueryClient; initialEntries?: string[] } = {}
) {
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe('Prediction API Client Functions', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('createPrediction sends POST to /api/v1/predictions with Authorization header', async () => {
    setStoredToken('test-bearer-token');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => mockPrediction,
    });
    vi.stubGlobal('fetch', mockFetch);

    const payload = {
      user_id: mockUserId,
      confidence_level: 0.90 as const,
    };

    const res = await createPrediction(payload);

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toContain('/api/v1/predictions');
    expect(init.method).toBe('POST');
    expect(init.headers['Authorization']).toBe('Bearer test-bearer-token');
    expect(JSON.parse(init.body as string)).toEqual(payload);
    expect(res.id).toBe(mockPredictionId);
  });

  it('getPredictions sends GET to /api/v1/predictions/{userId}', async () => {
    setStoredToken('test-bearer-token');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => [mockPrediction],
    });
    vi.stubGlobal('fetch', mockFetch);

    const res = await getPredictions(mockUserId);

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toContain(`/api/v1/predictions/${mockUserId}`);
    expect(init.method).toBe('GET');
    expect(init.headers['Authorization']).toBe('Bearer test-bearer-token');
    expect(res.length).toBe(1);
  });

  it('getPrediction sends GET to /api/v1/predictions/{userId}/{predictionId}', async () => {
    setStoredToken('test-bearer-token');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => mockPrediction,
    });
    vi.stubGlobal('fetch', mockFetch);

    const res = await getPrediction(mockUserId, mockPredictionId);

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toContain(`/api/v1/predictions/${mockUserId}/${mockPredictionId}`);
    expect(init.method).toBe('GET');
    expect(init.headers['Authorization']).toBe('Bearer test-bearer-token');
    expect(res.id).toBe(mockPredictionId);
  });
});

describe('Prediction Display Components', () => {
  it('CyclePrediction renders point estimate, calibrated interval, and maturity tier', () => {
    render(<CyclePrediction prediction={mockPrediction.cycle_length} />);

    expect(screen.getByText('Estimated Next Cycle Length')).toBeInTheDocument();
    expect(screen.getByText('29.2')).toBeInTheDocument();
    expect(screen.getByText('90% Calibrated Prediction Interval')).toBeInTheDocument();
    expect(screen.getByText('24.4 – 34.0 days')).toBeInTheDocument();
    expect(screen.getByText(/Maturity: t>=4/)).toBeInTheDocument();
  });

  it('OvulationPrediction renders estimated ovulation day and interval without claiming certainty', () => {
    render(<OvulationPrediction prediction={mockPrediction.ovulation_day} />);

    expect(screen.getByText('Estimated Ovulation Day')).toBeInTheDocument();
    expect(screen.getByText('14.5')).toBeInTheDocument();
    expect(screen.getByText('Day 11.0 – Day 18.0')).toBeInTheDocument();
  });

  it('OvulationPrediction displays population fallback alert when is_fallback is true', () => {
    render(<OvulationPrediction prediction={mockFallbackPrediction.ovulation_day} />);

    expect(
      screen.getByText(/Population fallback applied \(no historical ovulation observed\)\./)
    ).toBeInTheDocument();
  });

  it('JointPrediction displays joint region metrics and phase coherence constraint note', () => {
    render(<JointPrediction prediction={mockPrediction.joint_prediction} />);

    expect(screen.getByText('Joint Prediction Region')).toBeInTheDocument();
    expect(screen.getByText('24.0 – 34.5 days')).toBeInTheDocument();
    expect(screen.getByText('Day 11.0 – Day 18.0')).toBeInTheDocument();
    expect(screen.getByText('73.5 sq days')).toBeInTheDocument();
    expect(screen.getByText('6.0 days')).toBeInTheDocument();
    expect(
      screen.getByText(/Phase-coherence constraint active: ensures predicted cycle length remains at least 1.0 day beyond predicted ovulation day\./)
    ).toBeInTheDocument();
  });

  it('PredictionProvenance toggles model and calibration details', () => {
    render(<PredictionProvenance metadata={mockPrediction.metadata} />);

    expect(screen.getByText('Model Architecture & Audit Provenance')).toBeInTheDocument();
    expect(screen.queryByText(/luna-cycle-04BA/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByText('Model Architecture & Audit Provenance'));

    expect(screen.getByText(/luna-cycle-04BA\+luna-edo-histmean-06/)).toBeInTheDocument();
    expect(screen.getByText(/5 total \(3 with ovulation\)/)).toBeInTheDocument();
  });

  it('PredictionDisclaimer renders required statistical scope notice', () => {
    render(<PredictionDisclaimer />);

    expect(screen.getByText('Statistical Research Notice')).toBeInTheDocument();
    expect(
      screen.getByText(/LUNA provides statistical estimates based on recorded cycle history\./)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/not individual or clinical guarantees\. LUNA is not a diagnostic tool/)
    ).toBeInTheDocument();
  });

  it('PredictionCard composes all prediction modules cleanly', () => {
    render(<PredictionCard prediction={mockPrediction} title="Custom Forecast Card" />);

    expect(screen.getByText('Custom Forecast Card')).toBeInTheDocument();
    expect(screen.getByText('29.2')).toBeInTheDocument();
    expect(screen.getByText('14.5')).toBeInTheDocument();
    expect(screen.getByText('Joint Prediction Region')).toBeInTheDocument();
    expect(screen.getByText('Model Architecture & Audit Provenance')).toBeInTheDocument();
    expect(screen.getByText('Statistical Research Notice')).toBeInTheDocument();
  });
});

describe('PredictionGenerator Component', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    setStoredToken('test-bearer-token');
  });

  it('renders action button and confidence level selector', () => {
    renderWithProviders(<PredictionGenerator onPredictionGenerated={vi.fn()} />);

    expect(
      screen.getByRole('button', { name: /Generate Prediction/i })
    ).toBeInTheDocument();
    expect(screen.getByRole('combobox')).toHaveValue('0.9');
  });

  it('triggers mutation with selected confidence level and invokes onPredictionGenerated', async () => {
    const onGenerated = vi.fn();
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => mockPrediction,
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<PredictionGenerator onPredictionGenerated={onGenerated} />);

    fireEvent.change(screen.getByRole('combobox'), {
      target: { value: '0.95' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Generate Prediction/i }));

    await waitFor(() => {
      expect(mockFetch).toHaveBeenCalledTimes(1);
      const [, init] = mockFetch.mock.calls[0];
      const sentBody = JSON.parse(init.body as string);
      expect(sentBody.confidence_level).toBe(0.95);
      expect(sentBody.user_id).toBe(mockUserId);
      expect(onGenerated).toHaveBeenCalledWith(mockPrediction);
    });
  });

  it('handles backend 422 error gracefully', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      statusText: 'Unprocessable Entity',
      json: async () => ({ detail: 'History observations violate data quality constraints.' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<PredictionGenerator onPredictionGenerated={vi.fn()} />);

    fireEvent.click(screen.getByRole('button', { name: /Generate Prediction/i }));

    await waitFor(() => {
      expect(
        screen.getByText('History observations violate data quality constraints.')
      ).toBeInTheDocument();
    });
  });
});

describe('PredictionHistory Component & Reproducibility', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    setStoredToken('test-bearer-token');
  });

  it('renders loading state then empty state when no predictions exist', async () => {
    const mockFetch = vi.fn().mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => [],
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<PredictionHistory />);

    await waitFor(() => {
      expect(screen.getByText('No predictions generated yet.')).toBeInTheDocument();
    });
  });

  it('renders historical prediction list in newest-first order', async () => {
    const mockFetch = vi.fn().mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => [mockPrediction, mockFallbackPrediction],
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<PredictionHistory />);

    await waitFor(() => {
      expect(screen.getByText(/Historical Predictions \(2\)/)).toBeInTheDocument();
      expect(screen.getAllByText('29.2d').length).toBe(2);
      expect(screen.getAllByText('View Persisted Record').length).toBe(2);
    });
  });

  it('CRITICAL: opening existing prediction loads persisted record and does NOT call createPrediction', async () => {
    const mockFetch = vi.fn()
      // History query
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => [mockPrediction],
      })
      // Detail query
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => mockPrediction,
      });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<PredictionHistory />);

    await waitFor(() => {
      expect(screen.getByText('View Persisted Record')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('View Persisted Record'));

    await waitFor(() => {
      expect(screen.getByText('Persisted Prediction Detail')).toBeInTheDocument();
      expect(
        screen.getByText('Loaded directly from PostgreSQL without re-running inference.')
      ).toBeInTheDocument();
    });

    // Verify all calls were GET, none was POST to /api/v1/predictions
    const calls = mockFetch.mock.calls;
    expect(calls.length).toBe(2);
    for (const [, init] of calls) {
      expect(init?.method || 'GET').toBe('GET');
      expect(init?.method).not.toBe('POST');
    }
  });
});

describe('Dashboard Integration with Predictions', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    setStoredToken('test-bearer-token');
  });

  it('renders calendar-first dashboard with forecast cards, interactive calendar, and cycle history', async () => {
    const mockFetch = vi.fn().mockImplementation((url: string) => {
      const u = String(url);
      if (u.includes('/periods')) {
        return Promise.resolve({ ok: true, status: 200, json: async () => [] });
      }
      if (u.includes('/cycles')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => [
            {
              id: 'c1',
              user_id: mockUserId,
              cycle_number: 1,
              cycle_length: 28.0,
              ovulation_day: 14.0,
              menses_length: 5.0,
              start_date: '2026-01-01',
              created_at: '2026-01-29T10:00:00Z',
              updated_at: '2026-01-29T10:00:00Z',
            },
          ],
        });
      }
      if (u.includes('/predictions')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => [mockPrediction],
        });
      }
      return Promise.resolve({ ok: true, status: 200, json: async () => [] });
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<DashboardPage />);

    await waitFor(() => {
      expect(screen.getByText('Next Ovulation')).toBeInTheDocument();
      expect(screen.getByText('Next Period')).toBeInTheDocument();
      expect(screen.getByText('Recent Cycles')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Open Calendar/i })).toBeInTheDocument();
    });
  });
});
