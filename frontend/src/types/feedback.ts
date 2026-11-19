/**
 * LUNA Prediction Feedback TypeScript Definitions
 * Aligned with FastAPI backend schemas (backend/app/schemas/feedback.py).
 */

export interface PredictionFeedbackCreateRequest {
  actual_cycle_id?: string | null;
  actual_cycle_length: number;
  actual_ovulation_day?: number | null;
  notes?: string | null;
}

export interface PredictionFeedbackResponse {
  id: string;
  prediction_id: string;
  actual_cycle_id?: string | null;
  feedback_timestamp: string;
  actual_cycle_length: number;
  actual_ovulation_day?: number | null;
  cycle_length_error: number;
  cycle_absolute_error: number;
  cycle_interval_contains_actual: boolean;
  ovulation_day_error?: number | null;
  ovulation_absolute_error?: number | null;
  ovulation_interval_contains_actual?: boolean | null;
  notes?: string | null;
  created_at: string;
}
