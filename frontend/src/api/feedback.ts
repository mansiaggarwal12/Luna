/**
 * LUNA Prediction Feedback API Integration
 * Maps to backend /api/v1/predictions/{id}/feedback endpoints.
 */

import { apiClient } from './client';
import type {
  PredictionFeedbackCreateRequest,
  PredictionFeedbackResponse,
} from '../types/feedback';

export async function submitPredictionFeedback(
  predictionId: string,
  data: PredictionFeedbackCreateRequest
): Promise<PredictionFeedbackResponse> {
  return apiClient<PredictionFeedbackResponse>(
    `/api/v1/predictions/${predictionId}/feedback`,
    {
      method: 'POST',
      body: JSON.stringify(data),
      requiresAuth: true,
    }
  );
}

export async function getPredictionFeedback(
  predictionId: string
): Promise<PredictionFeedbackResponse> {
  return apiClient<PredictionFeedbackResponse>(
    `/api/v1/predictions/${predictionId}/feedback`,
    {
      method: 'GET',
      requiresAuth: true,
    }
  );
}

export async function getUserFeedbacks(
  userId: string
): Promise<PredictionFeedbackResponse[]> {
  return apiClient<PredictionFeedbackResponse[]>(
    `/api/v1/predictions/${userId}/feedbacks/all`,
    {
      method: 'GET',
      requiresAuth: true,
    }
  );
}
