import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Activity, Loader2, AlertCircle, RefreshCw, Calendar, Target } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { getEvaluationMetrics } from '../../api/evaluation';
import type { EvaluationDashboardResponse } from '../../types/evaluation';
import { EvaluationSummary } from './EvaluationSummary';
import { MetricCard } from './MetricCard';
import { CoverageTable } from './CoverageTable';
import { PredictionVsActual } from './PredictionVsActual';
import { ErrorDistribution } from './ErrorDistribution';
import { SubgroupEvaluation } from './SubgroupEvaluation';
import { EvaluationEmptyState } from './EvaluationEmptyState';
import { Button } from '../../components/ui/Button';

export const EvaluationDashboard: React.FC = () => {
  const { user } = useAuth();

  const {
    data,
    isLoading,
    isError,
    error,
    refetch,
    isFetching,
  } = useQuery<EvaluationDashboardResponse>({
    queryKey: ['evaluation', user?.id],
    queryFn: () => {
      if (!user?.id) throw new Error('User identity required');
      return getEvaluationMetrics(user.id);
    },
    enabled: !!user?.id,
    staleTime: 60 * 1000,
  });

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center py-12 text-slate-400">
        <Loader2 className="h-7 w-7 animate-spin text-indigo-600 mb-2" />
        <p className="text-xs font-medium text-slate-500">Loading evaluation analytics...</p>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800 space-y-2">
        <div className="flex items-center gap-2">
          <AlertCircle className="h-4 w-4 text-rose-600" />
          <p className="font-semibold text-sm">Unable to load evaluation dashboard</p>
        </div>
        <p>{error instanceof Error ? error.message : 'Server error occurred'}</p>
        <Button
          variant="outline"
          onClick={() => refetch()}
          className="text-xs py-1 px-3 bg-white hover:bg-slate-50"
        >
          Retry
        </Button>
      </div>
    );
  }

  if (!data || data.summary.evaluated_predictions === 0) {
    return (
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <Activity className="h-4 w-4" />
            </div>
            <h3 className="text-lg font-bold text-slate-900">
              Evaluation & Performance Dashboard
            </h3>
          </div>
        </div>
        <EvaluationEmptyState />
      </div>
    );
  }

  const { summary, cycle_metrics, ovulation_metrics, confidence_coverage, subgroups, data_points } = data;

  return (
    <div className="space-y-6">
      {/* Dashboard Section Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-200 pb-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <Activity className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-slate-900">
              Evaluation & Performance Dashboard
            </h3>
            <p className="text-xs text-slate-500">
              Descriptive statistical evaluation comparing stored predictions with recorded actual outcomes.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => refetch()}
          disabled={isFetching}
          className="inline-flex items-center gap-1.5 text-xs text-slate-500 hover:text-indigo-600 self-start sm:self-auto"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? 'animate-spin' : ''}`} />
          <span>Refresh Analytics</span>
        </button>
      </div>

      {/* 1. Summary Counts */}
      <EvaluationSummary summary={summary} />

      {/* 2. Cycle Length Metrics */}
      <div className="space-y-3">
        <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
          <Calendar className="h-3.5 w-3.5 text-indigo-600" />
          <span>Cycle Length Prediction Metrics ({cycle_metrics.evaluated_count} evaluated)</span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <MetricCard
            title="MAE"
            value={cycle_metrics.mae}
            unit="days"
            description="Mean Absolute Error"
          />
          <MetricCard
            title="RMSE"
            value={cycle_metrics.rmse}
            unit="days"
            description="Root Mean Squared Error"
          />
          <MetricCard
            title="Signed Error"
            value={
              cycle_metrics.mean_signed_error !== null && cycle_metrics.mean_signed_error !== undefined
                ? cycle_metrics.mean_signed_error > 0
                  ? `+${cycle_metrics.mean_signed_error}`
                  : `${cycle_metrics.mean_signed_error}`
                : null
            }
            unit="days"
            description="Directional bias (observed - predicted)"
          />
          <MetricCard
            title="Median Abs Error"
            value={cycle_metrics.median_absolute_error}
            unit="days"
            description="Median magnitude"
          />
          <MetricCard
            title="Empirical Coverage"
            value={
              cycle_metrics.empirical_coverage !== null && cycle_metrics.empirical_coverage !== undefined
                ? `${(cycle_metrics.empirical_coverage * 100).toFixed(1)}%`
                : null
            }
            description="Outcomes inside interval"
          />
          <MetricCard
            title="Mean Width"
            value={cycle_metrics.mean_interval_width}
            unit="days"
            description="Average interval span"
          />
        </div>

        <p className="text-[11px] text-slate-500">
          Positive values indicate that observed values were, on average, higher than predicted values. Negative values indicate the opposite.
        </p>
      </div>

      {/* 3. Ovulation Day Metrics (if any evaluated) */}
      {ovulation_metrics.evaluated_count > 0 && (
        <div className="space-y-3">
          <div className="flex items-center gap-1.5 text-xs font-bold text-slate-800">
            <Target className="h-3.5 w-3.5 text-indigo-600" />
            <span>Estimated Ovulation Day Metrics ({ovulation_metrics.evaluated_count} evaluated)</span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <MetricCard
              title="MAE"
              value={ovulation_metrics.mae}
              unit="days"
              description="Mean Absolute Error"
            />
            <MetricCard
              title="RMSE"
              value={ovulation_metrics.rmse}
              unit="days"
              description="Root Mean Squared Error"
            />
            <MetricCard
              title="Signed Error"
              value={
                ovulation_metrics.mean_signed_error !== null && ovulation_metrics.mean_signed_error !== undefined
                  ? ovulation_metrics.mean_signed_error > 0
                    ? `+${ovulation_metrics.mean_signed_error}`
                    : `${ovulation_metrics.mean_signed_error}`
                  : null
              }
              unit="days"
              description="Directional bias (observed - predicted)"
            />
            <MetricCard
              title="Median Abs Error"
              value={ovulation_metrics.median_absolute_error}
              unit="days"
              description="Median magnitude"
            />
            <MetricCard
              title="Empirical Coverage"
              value={
                ovulation_metrics.empirical_coverage !== null && ovulation_metrics.empirical_coverage !== undefined
                  ? `${(ovulation_metrics.empirical_coverage * 100).toFixed(1)}%`
                  : null
              }
              description="Outcomes inside interval"
            />
            <MetricCard
              title="Mean Width"
              value={ovulation_metrics.mean_interval_width}
              unit="days"
              description="Average interval span"
            />
          </div>
        </div>
      )}

      {/* 4. Confidence Level Grouped Coverage */}
      <CoverageTable coverages={confidence_coverage} />

      {/* 5. Visualizations: Actual vs Predicted & Error Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <PredictionVsActual dataPoints={data_points} />
        <ErrorDistribution dataPoints={data_points} />
      </div>

      {/* 6. Subgroup Stratification */}
      <SubgroupEvaluation subgroups={subgroups} />

      {/* 7. Health / Evaluation Scope Disclaimer */}
      <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5 text-slate-500 text-[11px] leading-relaxed">
        <div className="flex items-start gap-2">
          <AlertCircle className="h-4 w-4 shrink-0 text-slate-400 mt-0.5" />
          <p>
            <strong>Evaluation Scope Notice:</strong> Performance metrics reflect observational comparisons between
            saved statistical predictions and reported actual cycle outcomes. Metrics depend entirely on the available
            application feedback cohort and do not constitute clinical trial validation, medical diagnosis, or a fertility guarantee.
          </p>
        </div>
      </div>
    </div>
  );
};
