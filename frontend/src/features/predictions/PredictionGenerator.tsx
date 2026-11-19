import React, { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Sparkles, Loader2, Sliders } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { createPrediction } from '../../api/predictions';
import { ApiClientError } from '../../api/client';
import type { SupportedConfidenceLevel, PredictionResponse } from '../../types/predictions';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { Alert } from '../../components/ui/Alert';

interface PredictionGeneratorProps {
  onPredictionGenerated: (prediction: PredictionResponse) => void;
  hasCycles?: boolean;
}

export const PredictionGenerator: React.FC<PredictionGeneratorProps> = ({
  onPredictionGenerated,
  hasCycles = true,
}) => {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [confidenceLevel, setConfidenceLevel] = useState<SupportedConfidenceLevel>(() => {
    try {
      const stored = localStorage.getItem('luna_default_confidence');
      if (stored === '0.8' || stored === '0.80') return 0.80;
      if (stored === '0.9' || stored === '0.90') return 0.90;
      if (stored === '0.95') return 0.95;
    } catch {
      // ignore
    }
    return 0.90;
  });
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: createPrediction,
    onSuccess: (data) => {
      if (user?.id) {
        queryClient.invalidateQueries({ queryKey: ['predictions', user.id] });
      }
      onPredictionGenerated(data);
    },
    onError: (err: unknown) => {
      if (err instanceof ApiClientError) {
        if (err.status === 422) {
          setError(err.message || 'Unable to generate prediction: cycle data does not meet data-quality requirements.');
        } else if (err.status === 403) {
          setError('Access denied: cannot generate predictions for another user.');
        } else if (err.status === 0) {
          setError('Unable to reach LUNA server. Please check your connection.');
        } else {
          setError(err.message || 'Failed to generate prediction. Please try again.');
        }
      } else {
        setError('An unexpected error occurred while generating prediction.');
      }
    },
  });

  const handleGenerate = () => {
    setError(null);
    if (!user?.id) {
      setError('Authenticated session required to generate predictions.');
      return;
    }

    mutation.mutate({
      user_id: user.id,
      confidence_level: confidenceLevel,
    });
  };

  return (
    <Card className="border-indigo-100 bg-gradient-to-br from-indigo-50/40 via-white to-violet-50/20">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6">
        <div className="space-y-1.5 max-w-xl">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-100 text-indigo-700">
              <Sparkles className="h-4 w-4" />
            </div>
            <h3 className="text-base font-bold text-slate-900">
              Generate Statistical Cycle Forecast
            </h3>
          </div>
          <p className="text-xs text-slate-600 leading-relaxed">
            Computes shrinkage-adjusted point estimates and calibrated conformal prediction intervals using your recorded completed cycle history. Predictions are stored securely in PostgreSQL.
          </p>
          {!hasCycles && (
            <p className="text-xs text-indigo-700 font-medium">
              Note: No completed cycles recorded yet. A population-based baseline prediction will be generated.
            </p>
          )}
        </div>

        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
          {/* Confidence Level Selector */}
          <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs">
            <Sliders className="h-3.5 w-3.5 text-slate-400" />
            <span className="text-slate-500 font-medium">Interval:</span>
            <select
              value={confidenceLevel}
              onChange={(e) => setConfidenceLevel(parseFloat(e.target.value) as SupportedConfidenceLevel)}
              disabled={mutation.isPending}
              className="bg-transparent font-semibold text-slate-800 focus:outline-none cursor-pointer"
            >
              <option value={0.80}>80% Calibrated</option>
              <option value={0.90}>90% Calibrated (Default)</option>
              <option value={0.95}>95% Calibrated</option>
            </select>
          </div>

          <Button
            onClick={handleGenerate}
            isLoading={mutation.isPending}
            disabled={mutation.isPending}
            className="flex items-center gap-2 whitespace-nowrap"
          >
            {mutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Generating prediction...</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                <span>Generate Prediction</span>
              </>
            )}
          </Button>
        </div>
      </div>

      {error && (
        <div className="mt-4">
          <Alert type="error" message={error} />
        </div>
      )}
    </Card>
  );
};
