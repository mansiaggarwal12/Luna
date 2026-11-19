/**
 * LUNA Evaluation API Integration
 * Maps to backend /api/v1/evaluation endpoints.
 */

import { apiClient } from './client';
import type { EvaluationDashboardResponse } from '../types/evaluation';

export async function getEvaluationMetrics(
  userId: string
): Promise<EvaluationDashboardResponse> {
  return apiClient<EvaluationDashboardResponse>(`/api/v1/evaluation/${userId}`, {
    method: 'GET',
    requiresAuth: true,
  });
}
