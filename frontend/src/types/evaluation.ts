/**
 * LUNA Evaluation & Performance TypeScript Definitions
 * Aligned with backend/app/schemas/evaluation.py
 */

export interface EvaluationSummaryResponse {
  total_predictions: number;
  evaluated_predictions: number;
  cycle_evaluated_count: number;
  ovulation_evaluated_count: number;
}

export interface MetricGroupResponse {
  evaluated_count: number;
  mae?: number | null;
  rmse?: number | null;
  mean_signed_error?: number | null;
  median_absolute_error?: number | null;
  empirical_coverage?: number | null;
  mean_interval_width?: number | null;
  median_interval_width?: number | null;
}

export interface ConfidenceCoverageResponse {
  confidence_level: number;
  evaluated_count: number;
  empirical_coverage: number;
  mean_interval_width: number;
}

export interface SubgroupMetricResponse {
  subgroup_name: string;
  sample_size: number;
  mae?: number | null;
  empirical_coverage?: number | null;
  is_small_sample: boolean;
}

export interface EvaluatedDataPoint {
  prediction_id: string;
  prediction_timestamp: string;
  predicted_cycle_length: number;
  actual_cycle_length: number;
  cycle_error: number;
  cycle_absolute_error: number;
  cycle_in_interval: boolean;
  predicted_ovulation_day?: number | null;
  actual_ovulation_day?: number | null;
  ovulation_error?: number | null;
  ovulation_absolute_error?: number | null;
  ovulation_in_interval?: boolean | null;
}

export interface EvaluationDashboardResponse {
  user_id: string;
  summary: EvaluationSummaryResponse;
  cycle_metrics: MetricGroupResponse;
  ovulation_metrics: MetricGroupResponse;
  confidence_coverage: ConfidenceCoverageResponse[];
  subgroups: SubgroupMetricResponse[];
  data_points: EvaluatedDataPoint[];
}
