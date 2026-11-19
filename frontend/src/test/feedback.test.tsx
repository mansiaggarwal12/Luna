import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { FeedbackForm } from '../features/feedback/FeedbackForm';
import { FeedbackResult } from '../features/feedback/FeedbackResult';
import { FeedbackHistory } from '../features/feedback/FeedbackHistory';
import { PredictionCard } from '../features/predictions/PredictionCard';
import { PredictionHistory } from '../features/predictions/PredictionHistory';
import * as feedbackApi from '../api/feedback';
import * as predictionsApi from '../api/predictions';
import type { PredictionFeedbackResponse } from '../types/feedback';
import type { PredictionResponse } from '../types/predictions';

// Mock useAuth hook
vi.mock('../hooks/useAuth', () => ({
  useAuth: () => ({
    user: { id: 'user-1234', email: 'test@example.com' },
    token: 'fake-jwt-token',
    isAuthenticated: true,
  }),
}));

const mockPredictionId = 'pred-0000-1111-2222-333333333333';

const mockBasePrediction: PredictionResponse = {
  id: mockPredictionId,
  user_id: 'user-1234',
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
    history_count: 4,
    edo_history_count: 4,
    is_cold_start: false,
    disclaimer: 'Statistical prediction interval for personal tracking only.',
  },
  feedback: null,
};

const mockFeedback: PredictionFeedbackResponse = {
  id: 'fb-5555',
  prediction_id: mockPredictionId,
  actual_cycle_id: null,
  feedback_timestamp: '2026-09-20T14:00:00Z',
  actual_cycle_length: 28.0,
  actual_ovulation_day: 14.0,
  cycle_length_error: -1.2,
  cycle_absolute_error: 1.2,
  cycle_interval_contains_actual: true,
  ovulation_day_error: -0.5,
  ovulation_absolute_error: 0.5,
  ovulation_interval_contains_actual: true,
  notes: 'Recorded with strip test',
  created_at: '2026-09-20T14:00:00Z',
};

describe('Phase 8: Prediction Feedback + Actual Outcome Tracking', () => {
  let queryClient: QueryClient;

  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
      },
    });
    vi.restoreAllMocks();
  });

  const renderWithClient = (ui: React.ReactElement) => {
    return render(
      <QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>
    );
  };

  // ────────────────────────────────────────────────────────────────────────────
  // FeedbackForm Tests
  // ────────────────────────────────────────────────────────────────────────────
  describe('FeedbackForm', () => {
    it('renders supported fields with application data-quality bounds', () => {
      renderWithClient(
        <FeedbackForm
          predictionId={mockPredictionId}
          predictedCycleLength={29.2}
          onSuccess={vi.fn()}
        />
      );

      expect(screen.getByLabelText(/Actual Cycle Length/i)).toBeInTheDocument();
      expect(screen.getByLabelText(/Observed Ovulation Day/i)).toBeInTheDocument();
      expect(screen.getByLabelText(/Observation Notes/i)).toBeInTheDocument();
      expect(screen.getByText(/Application bounds: 14.0–70.0 days/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Submit Actual Outcome/i })).toBeInTheDocument();
    });

    it('submits valid actual outcome and calls onSuccess', async () => {
      const onSuccess = vi.fn();
      const submitSpy = vi
        .spyOn(feedbackApi, 'submitPredictionFeedback')
        .mockResolvedValueOnce(mockFeedback);

      renderWithClient(
        <FeedbackForm
          predictionId={mockPredictionId}
          predictedCycleLength={29.2}
          onSuccess={onSuccess}
        />
      );

      const cycleInput = screen.getByLabelText(/Actual Cycle Length/i);
      fireEvent.change(cycleInput, { target: { value: '28.0' } });

      const ovInput = screen.getByLabelText(/Observed Ovulation Day/i);
      fireEvent.change(ovInput, { target: { value: '14.0' } });

      const notesInput = screen.getByLabelText(/Observation Notes/i);
      fireEvent.change(notesInput, { target: { value: 'Recorded with strip test' } });

      fireEvent.click(screen.getByRole('button', { name: /Submit Actual Outcome/i }));

      await waitFor(() => {
        expect(submitSpy).toHaveBeenCalledWith(mockPredictionId, {
          actual_cycle_length: 28.0,
          actual_ovulation_day: 14.0,
          notes: 'Recorded with strip test',
        });
        expect(onSuccess).toHaveBeenCalledWith(mockFeedback);
      });
    });

    it('rejects cycle length outside application bounds (< 14.0d)', async () => {
      const submitSpy = vi.spyOn(feedbackApi, 'submitPredictionFeedback');

      renderWithClient(
        <FeedbackForm
          predictionId={mockPredictionId}
          onSuccess={vi.fn()}
        />
      );

      const cycleInput = screen.getByLabelText(/Actual Cycle Length/i);
      fireEvent.change(cycleInput, { target: { value: '10.0' } });

      fireEvent.click(screen.getByRole('button', { name: /Submit Actual Outcome/i }));

      await waitFor(() => {
        expect(screen.getByText(/must be at least 14.0 days/i)).toBeInTheDocument();
        expect(submitSpy).not.toHaveBeenCalled();
      });
    });

    it('rejects ovulation day that does not precede cycle end by 1.0 day', async () => {
      const submitSpy = vi.spyOn(feedbackApi, 'submitPredictionFeedback');

      renderWithClient(
        <FeedbackForm
          predictionId={mockPredictionId}
          onSuccess={vi.fn()}
        />
      );

      const cycleInput = screen.getByLabelText(/Actual Cycle Length/i);
      fireEvent.change(cycleInput, { target: { value: '28.0' } });

      const ovInput = screen.getByLabelText(/Observed Ovulation Day/i);
      fireEvent.change(ovInput, { target: { value: '28.0' } });

      fireEvent.click(screen.getByRole('button', { name: /Submit Actual Outcome/i }));

      await waitFor(() => {
        expect(
          screen.getByText(/must precede cycle end by at least 1.0 day/i)
        ).toBeInTheDocument();
        expect(submitSpy).not.toHaveBeenCalled();
      });
    });

    it('allows ovulation day to remain absent / optional', async () => {
      const onSuccess = vi.fn();
      const submitSpy = vi
        .spyOn(feedbackApi, 'submitPredictionFeedback')
        .mockResolvedValueOnce({ ...mockFeedback, actual_ovulation_day: null });

      renderWithClient(
        <FeedbackForm
          predictionId={mockPredictionId}
          onSuccess={onSuccess}
        />
      );

      const cycleInput = screen.getByLabelText(/Actual Cycle Length/i);
      fireEvent.change(cycleInput, { target: { value: '30.0' } });

      fireEvent.click(screen.getByRole('button', { name: /Submit Actual Outcome/i }));

      await waitFor(() => {
        expect(submitSpy).toHaveBeenCalledWith(mockPredictionId, {
          actual_cycle_length: 30.0,
          actual_ovulation_day: null,
          notes: null,
        });
        expect(onSuccess).toHaveBeenCalled();
      });
    });

    it('displays server error when duplicate feedback is rejected (409)', async () => {
      const { ApiClientError } = await import('../api/client');
      vi.spyOn(feedbackApi, 'submitPredictionFeedback').mockRejectedValueOnce(
        new ApiClientError(409, 'Duplicate feedback')
      );

      renderWithClient(
        <FeedbackForm
          predictionId={mockPredictionId}
          onSuccess={vi.fn()}
        />
      );

      fireEvent.click(screen.getByRole('button', { name: /Submit Actual Outcome/i }));

      await waitFor(() => {
        expect(
          screen.getByText(/Evaluation feedback has already been recorded/i)
        ).toBeInTheDocument();
      });
    });
  });

  // ────────────────────────────────────────────────────────────────────────────
  // FeedbackResult Tests
  // ────────────────────────────────────────────────────────────────────────────
  describe('FeedbackResult', () => {
    it('renders actual outcome, signed error, absolute error, and interval inclusion', () => {
      renderWithClient(
        <FeedbackResult
          feedback={mockFeedback}
          predictedCyclePoint={29.2}
          predictedCycleInterval={{ lower: 24.4, upper: 34.0 }}
          predictedOvulationPoint={14.5}
          predictedOvulationInterval={{ lower: 11.0, upper: 18.0 }}
        />
      );

      expect(screen.getByText('Evaluation Recorded')).toBeInTheDocument();
      expect(screen.getByText('28.0d')).toBeInTheDocument();
      expect(screen.getByText('-1.2d')).toBeInTheDocument();
      expect(screen.getByText('1.2d')).toBeInTheDocument();
      expect(screen.getAllByText('Inside prediction interval')).toHaveLength(2);
      expect(screen.getByText('Recorded with strip test')).toBeInTheDocument();
    });

    it('renders neutral scientific notice and avoids medical judgments', () => {
      const { container } = renderWithClient(<FeedbackResult feedback={mockFeedback} />);

      expect(
        screen.getByText(/Prediction error reflects mathematical variance and does not constitute a clinical or medical judgment/i)
      ).toBeInTheDocument();

      const text = container.textContent || '';
      expect(text).not.toMatch(/\bcorrect\b/i);
      expect(text).not.toMatch(/\bhealthy\b/i);
      expect(text).not.toMatch(/\babnormal\b/i);
    });

    it('renders outside interval badge when actual outcome fell outside prediction interval', () => {
      const outsideFeedback: PredictionFeedbackResponse = {
        ...mockFeedback,
        actual_cycle_length: 36.0,
        cycle_length_error: 6.8,
        cycle_absolute_error: 6.8,
        cycle_interval_contains_actual: false,
      };

      renderWithClient(<FeedbackResult feedback={outsideFeedback} />);

      expect(screen.getByText('Outside prediction interval')).toBeInTheDocument();
    });
  });

  // ────────────────────────────────────────────────────────────────────────────
  // PredictionCard Integration Tests
  // ────────────────────────────────────────────────────────────────────────────
  describe('PredictionCard Integration', () => {
    it('offers "Record actual outcome" button for unevaluated persisted prediction', () => {
      renderWithClient(<PredictionCard prediction={mockBasePrediction} />);

      const button = screen.getByRole('button', { name: /Record actual outcome/i });
      expect(button).toBeInTheDocument();
      expect(screen.getByText(/Completed this cycle\?/i)).toBeInTheDocument();
    });

    it('opens FeedbackForm when "Record actual outcome" button is clicked', () => {
      renderWithClient(<PredictionCard prediction={mockBasePrediction} />);

      fireEvent.click(screen.getByRole('button', { name: /Record actual outcome/i }));

      expect(screen.getByText('Record Actual Completed Outcome')).toBeInTheDocument();
      expect(screen.getByLabelText(/Actual Cycle Length/i)).toBeInTheDocument();
    });

    it('displays FeedbackResult directly when prediction already has feedback', () => {
      const evaluatedPrediction: PredictionResponse = {
        ...mockBasePrediction,
        feedback: mockFeedback,
      };

      renderWithClient(<PredictionCard prediction={evaluatedPrediction} />);

      expect(screen.queryByRole('button', { name: /Record actual outcome/i })).not.toBeInTheDocument();
      expect(screen.getByText('Evaluation Recorded')).toBeInTheDocument();
      expect(screen.getByText('28.0d')).toBeInTheDocument();
    });
  });

  // ────────────────────────────────────────────────────────────────────────────
  // PredictionHistory Integration Tests
  // ────────────────────────────────────────────────────────────────────────────
  describe('PredictionHistory UX', () => {
    it('distinguishes "Evaluated" from "Not yet evaluated" predictions in list', async () => {
      const evaluatedPred = { ...mockBasePrediction, id: 'pred-eval', feedback: mockFeedback };
      const unevaluatedPred = { ...mockBasePrediction, id: 'pred-uneval', feedback: null };

      vi.spyOn(predictionsApi, 'getPredictions').mockResolvedValueOnce([
        evaluatedPred,
        unevaluatedPred,
      ]);

      renderWithClient(<PredictionHistory />);

      await waitFor(() => {
        expect(screen.getByText('Evaluated')).toBeInTheDocument();
        expect(screen.getByText('Not yet evaluated')).toBeInTheDocument();
        expect(screen.getByText('View Evaluation & Detail')).toBeInTheDocument();
        expect(screen.getByText('View Persisted Record')).toBeInTheDocument();
      });
    });
  });

  // ────────────────────────────────────────────────────────────────────────────
  // FeedbackHistory Tests
  // ────────────────────────────────────────────────────────────────────────────
  describe('FeedbackHistory', () => {
    it('renders evaluation history list with observed cycle and error', async () => {
      vi.spyOn(feedbackApi, 'getUserFeedbacks').mockResolvedValueOnce([mockFeedback]);

      renderWithClient(<FeedbackHistory />);

      await waitFor(() => {
        expect(screen.getByText(/Evaluation History \(1\)/i)).toBeInTheDocument();
        expect(screen.getByText('28.0d')).toBeInTheDocument();
        expect(screen.getByText('-1.2d')).toBeInTheDocument();
        expect(screen.getByText('Cycle inside interval')).toBeInTheDocument();
      });
    });

    it('renders empty state message when no feedback exists', async () => {
      vi.spyOn(feedbackApi, 'getUserFeedbacks').mockResolvedValueOnce([]);

      renderWithClient(<FeedbackHistory />);

      await waitFor(() => {
        expect(
          screen.getByText(/No prediction evaluations recorded yet/i)
        ).toBeInTheDocument();
      });
    });
  });

  // ────────────────────────────────────────────────────────────────────────────
  // Critical Reproducibility Test
  // ────────────────────────────────────────────────────────────────────────────
  describe('Critical Reproducibility', () => {
    it('VERIFIES feedback recording and retrieval NEVER triggers POST /api/v1/predictions', async () => {
      const createPredSpy = vi.spyOn(predictionsApi, 'createPrediction');
      const submitSpy = vi
        .spyOn(feedbackApi, 'submitPredictionFeedback')
        .mockResolvedValueOnce(mockFeedback);

      renderWithClient(
        <FeedbackForm
          predictionId={mockPredictionId}
          onSuccess={vi.fn()}
        />
      );

      fireEvent.click(screen.getByRole('button', { name: /Submit Actual Outcome/i }));

      await waitFor(() => {
        expect(submitSpy).toHaveBeenCalled();
      });

      // Verification: createPrediction must NOT have been called
      expect(createPredSpy).not.toHaveBeenCalled();
    });
  });
});
