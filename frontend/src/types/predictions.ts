/**
 * LUNA Prediction TypeScript Definitions
 * Aligned with FastAPI backend schemas (backend/app/schemas/predictions.py).
 */

export type SupportedConfidenceLevel = 0.80 | 0.90 | 0.95;

export interface PredictionRequest {
  user_id?: string | null;
  cycles?: Array<{
    cycle_number: number;
    cycle_length: number;
    ovulation_day?: number | null;
    menses_length?: number | null;
    start_date?: string | null;
  }> | null;
  confidence_level?: SupportedConfidenceLevel;
}

export interface CyclePredictionResponse {
  point: number;
  lower: number;
  upper: number;
  width: number;
  confidence_level: number;
  maturity_tier: string;
  model_version: string;
  calibration_version: string;
}

export interface OvulationPredictionResponse {
  point: number;
  lower: number;
  upper: number;
  width: number;
  confidence_level: number;
  is_fallback: boolean;
  maturity_tier: string;
  model_version: string;
  calibration_version: string;
}

export interface JointPredictionResponse {
  cycle_lower: number;
  cycle_upper: number;
  ovulation_lower: number;
  ovulation_upper: number;
  area: number;
  min_implied_luteal: number;
  coherence_constraint_applied: boolean;
  confidence_level: number;
  model_version: string;
  calibration_version: string;
}

export interface PredictionMetadataResponse {
  model_version: string;
  calibration_version: string;
  prediction_timestamp: string;
  maturity_level: string;
  history_count: number;
  edo_history_count: number;
  is_cold_start: boolean;
  disclaimer: string;
}

import type { PredictionFeedbackResponse } from './feedback';

export interface PredictionResponse {
  id: string | null;
  user_id: string | null;
  cycle_length: CyclePredictionResponse;
  ovulation_day: OvulationPredictionResponse;
  joint_prediction: JointPredictionResponse;
  metadata: PredictionMetadataResponse;
  feedback?: PredictionFeedbackResponse | null;
}
