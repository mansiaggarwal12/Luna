import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { EvaluationDashboard } from '../features/evaluation/EvaluationDashboard';
import { EvaluationSummary } from '../features/evaluation/EvaluationSummary';
import { MetricCard } from '../features/evaluation/MetricCard';
import { CoverageTable } from '../features/evaluation/CoverageTable';
import { PredictionVsActual } from '../features/evaluation/PredictionVsActual';
import { ErrorDistribution } from '../features/evaluation/ErrorDistribution';
import { SubgroupEvaluation } from '../features/evaluation/SubgroupEvaluation';
import { EvaluationEmptyState } from '../features/evaluation/EvaluationEmptyState';
import * as evaluationApi from '../api/evaluation';
import * as predictionsApi from '../api/predictions';
import type { EvaluationDashboardResponse } from '../types/evaluation';

// Mock useAuth hook
vi.mock('../hooks/useAuth', () => ({
  useAuth: () => ({
    user: { id: 'user-1234', email: 'eval_test@example.com' },
    token: 'fake-jwt-token',
    isAuthenticated: true,
  }),
}));

const mockEvaluationData: EvaluationDashboardResponse = {
  user_id: 'user-1234',
  summary: {
    total_predictions: 10,
    evaluated_predictions: 6,
    cycle_evaluated_count: 6,
    ovulation_evaluated_count: 4,
  },
  cycle_metrics: {
    evaluated_count: 6,
    mae: 1.85,
    rmse: 2.34,
    mean_signed_error: 0.42,
    median_absolute_error: 1.5,
    empirical_coverage: 0.8333,
    mean_interval_width: 9.6,
    median_interval_width: 9.6,
  },
  ovulation_metrics: {
    evaluated_count: 4,
    mae: 1.25,
    rmse: 1.58,
    mean_signed_error: -0.25,
    median_absolute_error: 1.0,
    empirical_coverage: 1.0,
    mean_interval_width: 7.0,
    median_interval_width: 7.0,
  },
  confidence_coverage: [
    {
      confidence_level: 0.90,
      evaluated_count: 6,
      empirical_coverage: 0.8333,
      mean_interval_width: 9.6,
    },
  ],
  subgroups: [
    {
      subgroup_name: 't=1',
      sample_size: 1,
      mae: 3.2,
      empirical_coverage: 1.0,
      is_small_sample: true,
    },
    {
      subgroup_name: 't>=4',
      sample_size: 5,
      mae: 1.58,
      empirical_coverage: 0.8,
      is_small_sample: false,
    },
  ],
  data_points: [
    {
      prediction_id: 'pred-1',
      prediction_timestamp: '2026-09-18T10:00:00Z',
      predicted_cycle_length: 29.2,
      actual_cycle_length: 28.0,
      cycle_error: -1.2,
      cycle_absolute_error: 1.2,
      cycle_in_interval: true,
      predicted_ovulation_day: 14.5,
      actual_ovulation_day: 14.0,
      ovulation_error: -0.5,
      ovulation_absolute_error: 0.5,
      ovulation_in_interval: true,
    },
    {
      prediction_id: 'pred-2',
      prediction_timestamp: '2026-09-19T10:00:00Z',
      predicted_cycle_length: 28.0,
      actual_cycle_length: 34.0,
      cycle_error: 6.0,
      cycle_absolute_error: 6.0,
      cycle_in_interval: false,
      predicted_ovulation_day: 14.0,
      actual_ovulation_day: null,
      ovulation_error: null,
      ovulation_absolute_error: null,
      ovulation_in_interval: null,
    },
  ],
};

describe('Phase 9: Evaluation & Performance Dashboard', () => {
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
  // Unit & Sub-component Tests
  // ────────────────────────────────────────────────────────────────────────────
  describe('Sub-components', () => {
    it('MetricCard renders title, formatted value, unit, and description', () => {
      render(
        <MetricCard
          title="Mean Absolute Error"
          value={1.85}
          unit="days"
          description="Average magnitude of error"
          badge="Evaluated"
        />
      );

      expect(screen.getByText('Mean Absolute Error')).toBeInTheDocument();
      expect(screen.getByText('1.85 days')).toBeInTheDocument();
      expect(screen.getByText('Average magnitude of error')).toBeInTheDocument();
      expect(screen.getByText('Evaluated')).toBeInTheDocument();
    });

    it('EvaluationSummary renders all four tracking metrics', () => {
      render(<EvaluationSummary summary={mockEvaluationData.summary} />);

      expect(screen.getByText('10')).toBeInTheDocument();
      expect(screen.getAllByText('6')).toHaveLength(2);
      expect(screen.getByText('4')).toBeInTheDocument();
      expect(screen.getByText(/Predictions Generated/i)).toBeInTheDocument();
      expect(screen.getByText(/Predictions Evaluated/i)).toBeInTheDocument();
      expect(screen.getByText(/Cycle Outcomes/i)).toBeInTheDocument();
      expect(screen.getByText(/Ovulation Outcomes/i)).toBeInTheDocument();
    });

    it('CoverageTable renders nominal levels, sample size, empirical coverage, and width', () => {
      render(<CoverageTable coverages={mockEvaluationData.confidence_coverage} />);

      expect(screen.getByText('90%')).toBeInTheDocument();
      expect(screen.getByText('6')).toBeInTheDocument();
      expect(screen.getByText('83.3%')).toBeInTheDocument();
      expect(screen.getByText('9.6 days')).toBeInTheDocument();
    });

    it('SubgroupEvaluation renders maturity tiers and flags small samples (n < 3)', () => {
      render(<SubgroupEvaluation subgroups={mockEvaluationData.subgroups} />);

      expect(screen.getByText('Maturity t=1')).toBeInTheDocument();
      expect(screen.getByText('Maturity t>=4')).toBeInTheDocument();
      expect(screen.getByText(/Small sample \(n < 3\) – estimates may be unstable/i)).toBeInTheDocument();
      expect(screen.getByText('Stable')).toBeInTheDocument();
    });

    it('PredictionVsActual renders SVG scatter chart with point coordinates and legend', () => {
      render(<PredictionVsActual dataPoints={mockEvaluationData.data_points} />);

      expect(screen.getByText(/Actual vs\. Predicted Outcomes/i)).toBeInTheDocument();
      expect(screen.getByText(/Inside interval \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Outside interval \(1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Identity line \(y = x\)/i)).toBeInTheDocument();
    });

    it('ErrorDistribution renders binned histogram bars', () => {
      render(<ErrorDistribution dataPoints={mockEvaluationData.data_points} />);

      expect(screen.getByText(/Absolute Error Distribution/i)).toBeInTheDocument();
      expect(screen.getByText('1.0 – 2.0d')).toBeInTheDocument();
      expect(screen.getByText('≥ 4.0d')).toBeInTheDocument();
    });

    it('EvaluationEmptyState renders neutral explanatory message', () => {
      render(<EvaluationEmptyState />);

      expect(screen.getByText(/No evaluated predictions yet/i)).toBeInTheDocument();
      expect(
        screen.getByText(/Evaluation summarizes stored predictions that have been paired with recorded actual outcomes/i)
      ).toBeInTheDocument();
    });
  });

  // ────────────────────────────────────────────────────────────────────────────
  // Full EvaluationDashboard Integration Tests
  // ────────────────────────────────────────────────────────────────────────────
  // ────────────────────────────────────────────────────────────────────────────
  // Full EvaluationDashboard Integration Tests
  // ────────────────────────────────────────────────────────────────────────────
  describe('EvaluationDashboard', () => {
    it('renders full evaluation dashboard when evaluated predictions exist', async () => {
      vi.spyOn(evaluationApi, 'getEvaluationMetrics').mockResolvedValueOnce(mockEvaluationData);

      renderWithClient(<EvaluationDashboard />);

      await waitFor(() => {
        expect(screen.getByText('Evaluation & Performance Dashboard')).toBeInTheDocument();
        expect(screen.getByText('1.85 days')).toBeInTheDocument();
        expect(screen.getByText('2.34 days')).toBeInTheDocument();
        expect(screen.getByText('+0.42 days')).toBeInTheDocument();
        expect(screen.getAllByText('83.3%').length).toBeGreaterThanOrEqual(1);
        expect(screen.getByText(/Cycle Length Prediction Metrics/i)).toBeInTheDocument();
        expect(screen.getByText(/Estimated Ovulation Day Metrics/i)).toBeInTheDocument();
        expect(
          screen.getByText(
            /Positive values indicate that observed values were, on average, higher than predicted values\. Negative values indicate the opposite\./i
          )
        ).toBeInTheDocument();
      });
    });

    it('renders empty state when user has predictions but no feedback (evaluated = 0)', async () => {
      const emptyData: EvaluationDashboardResponse = {
        ...mockEvaluationData,
        summary: {
          total_predictions: 5,
          evaluated_predictions: 0,
          cycle_evaluated_count: 0,
          ovulation_evaluated_count: 0,
        },
      };

      vi.spyOn(evaluationApi, 'getEvaluationMetrics').mockResolvedValueOnce(emptyData);

      renderWithClient(<EvaluationDashboard />);

      await waitFor(() => {
        expect(screen.getByText(/No evaluated predictions yet/i)).toBeInTheDocument();
      });
    });

    it('renders server error alert with retry button on API failure', async () => {
      vi.spyOn(evaluationApi, 'getEvaluationMetrics').mockRejectedValueOnce(
        new Error('Network connection failure')
      );

      renderWithClient(<EvaluationDashboard />);

      await waitFor(() => {
        expect(screen.getByText(/Unable to load evaluation dashboard/i)).toBeInTheDocument();
        expect(screen.getByText('Network connection failure')).toBeInTheDocument();
        expect(screen.getByRole('button', { name: /Retry/i })).toBeInTheDocument();
      });
    });

    it('strictly avoids non-neutral clinical or judgmental terminology', async () => {
      vi.spyOn(evaluationApi, 'getEvaluationMetrics').mockResolvedValueOnce(mockEvaluationData);

      const { container } = renderWithClient(<EvaluationDashboard />);

      await waitFor(() => {
        expect(screen.getByText('Evaluation & Performance Dashboard')).toBeInTheDocument();
      });

      const text = container.textContent || '';
      expect(text).not.toMatch(/\bcorrect\b/i);
      expect(text).not.toMatch(/\bincorrect\b/i);
      expect(text).not.toMatch(/\bgood\b/i);
      expect(text).not.toMatch(/\bbad\b/i);
      expect(text).not.toMatch(/\baccurate\b/i);
      expect(text).not.toMatch(/\binaccurate\b/i);
      expect(text).not.toMatch(/clinically accurate/i);
      expect(text).not.toMatch(/guaranteed/i);
      expect(text).not.toMatch(/safe for contraception/i);
      expect(text).not.toMatch(/abnormal/i);
    });

    it('verifies signed error convention display for positive and negative examples', async () => {
      const knownData: EvaluationDashboardResponse = {
        ...mockEvaluationData,
        cycle_metrics: {
          ...mockEvaluationData.cycle_metrics,
          mean_signed_error: 2.0,
        },
        ovulation_metrics: {
          ...mockEvaluationData.ovulation_metrics,
          mean_signed_error: -2.0,
        },
      };

      vi.spyOn(evaluationApi, 'getEvaluationMetrics').mockResolvedValueOnce(knownData);

      renderWithClient(<EvaluationDashboard />);

      await waitFor(() => {
        // Positive cycle signed error displays with explicit plus sign
        expect(screen.getByText('+2 days')).toBeInTheDocument();
        // Negative ovulation signed error displays with minus sign
        expect(screen.getByText('-2 days')).toBeInTheDocument();
      });
    });
  });

  // ────────────────────────────────────────────────────────────────────────────
  // Critical Reproducibility Test
  // ────────────────────────────────────────────────────────────────────────────
  describe('Critical Reproducibility', () => {
    it('VERIFIES opening evaluation dashboard NEVER triggers POST /api/v1/predictions', async () => {
      const createPredSpy = vi.spyOn(predictionsApi, 'createPrediction');
      vi.spyOn(evaluationApi, 'getEvaluationMetrics').mockResolvedValueOnce(mockEvaluationData);

      renderWithClient(<EvaluationDashboard />);

      await waitFor(() => {
        expect(screen.getByText('Evaluation & Performance Dashboard')).toBeInTheDocument();
      });

      // Verification: createPrediction must NOT have been called
      expect(createPredSpy).not.toHaveBeenCalled();
    });
  });
});
