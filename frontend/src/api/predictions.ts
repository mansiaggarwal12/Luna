/**
 * LUNA Predictions API Integration
 * Maps to backend /api/v1/predictions endpoints.
 */

import { apiClient } from './client';
import type { PredictionRequest, PredictionResponse } from '../types/predictions';

export async function createPrediction(
  data: PredictionRequest
): Promise<PredictionResponse> {
  return apiClient<PredictionResponse>('/api/v1/predictions', {
    method: 'POST',
    body: JSON.stringify(data),
    requiresAuth: true,
  });
}

export async function getPredictions(
  userId: string
): Promise<PredictionResponse[]> {
  return apiClient<PredictionResponse[]>(`/api/v1/predictions/${userId}`, {
    method: 'GET',
    requiresAuth: true,
  });
}

export async function getPrediction(
  userId: string,
  predictionId: string
): Promise<PredictionResponse> {
  return apiClient<PredictionResponse>(
    `/api/v1/predictions/${userId}/${predictionId}`,
    {
      method: 'GET',
      requiresAuth: true,
    }
  );
}
