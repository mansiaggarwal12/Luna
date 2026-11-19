import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { History, ChevronRight, X, Loader2 } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { getPredictions, getPrediction } from '../../api/predictions';
import type { PredictionResponse } from '../../types/predictions';
import { PredictionCard } from './PredictionCard';
import { Card } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';

interface PredictionHistoryProps {
  onSelectPrediction?: (prediction: PredictionResponse) => void;
}

export const PredictionHistory: React.FC<PredictionHistoryProps> = ({ onSelectPrediction }) => {
  const { user } = useAuth();
  const [selectedPredictionId, setSelectedPredictionId] = useState<string | null>(null);

  const {
    data: predictions,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery<PredictionResponse[]>({
    queryKey: ['predictions', user?.id],
    queryFn: () => {
      if (!user?.id) throw new Error('User identity required');
      return getPredictions(user.id);
    },
    enabled: !!user?.id,
    staleTime: 60 * 1000,
  });

  // Query single prediction detail when selected by ID without re-running inference
  const {
    data: selectedDetail,
    isLoading: isDetailLoading,
  } = useQuery<PredictionResponse>({
    queryKey: ['prediction', user?.id, selectedPredictionId],
    queryFn: () => {
      if (!user?.id || !selectedPredictionId) throw new Error('Required IDs missing');
      return getPrediction(user.id, selectedPredictionId);
    },
    enabled: !!user?.id && !!selectedPredictionId,
  });

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center py-8 text-slate-400">
        <Loader2 className="h-6 w-6 animate-spin text-indigo-600 mb-2" />
        <p className="text-xs font-medium text-slate-500">Loading prediction history...</p>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
        <p className="font-semibold">Unable to load prediction history</p>
        <p className="mt-0.5">{error instanceof Error ? error.message : 'Server error'}</p>
        <Button variant="outline" onClick={() => refetch()} className="mt-2 text-xs py-1 px-2.5 bg-white">
          Retry
        </Button>
      </div>
    );
  }

  if (!predictions || predictions.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-6 text-center text-xs text-slate-500">
        <History className="h-8 w-8 mx-auto text-slate-400 mb-2" />
        <p className="font-semibold text-slate-700 text-sm">No predictions generated yet.</p>
        <p className="mt-1 max-w-sm mx-auto">
          Add completed cycle history and generate your first statistical prediction.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between text-xs text-slate-500">
        <div className="flex items-center gap-1.5 font-semibold text-slate-800 text-sm">
          <History className="h-4 w-4 text-indigo-600" />
          <span>Historical Predictions ({predictions.length})</span>
        </div>
        <span>Ordered newest first</span>
      </div>

      {/* List of Previous Predictions */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {predictions.map((p) => {
          const formattedDate = new Date(p.metadata.prediction_timestamp).toLocaleDateString(undefined, {
            month: 'short',
            day: 'numeric',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
          });

          return (
            <Card
              key={p.id || p.metadata.prediction_timestamp}
              className={`hover:border-indigo-300 transition-colors cursor-pointer text-xs p-4 ${
                selectedPredictionId === p.id ? 'ring-2 ring-indigo-500 border-indigo-300' : ''
              }`}
              onClick={() => {
                if (p.id) {
                  setSelectedPredictionId(p.id);
                }
                if (onSelectPrediction) {
                  onSelectPrediction(p);
                }
              }}
            >
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-800">
                  {formattedDate}
                </span>
                <div className="flex items-center gap-1.5">
                  {p.feedback ? (
                    <span className="rounded bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                      Evaluated
                    </span>
                  ) : (
                    <span className="rounded bg-slate-100 border border-slate-200 px-1.5 py-0.5 text-[10px] font-medium text-slate-500">
                      Not yet evaluated
                    </span>
                  )}
                  <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[11px] font-medium text-indigo-700">
                    {Math.round(p.cycle_length.confidence_level * 100)}% Calibrated
                  </span>
                </div>
              </div>

              <div className="mt-3 grid grid-cols-2 gap-2 text-slate-600">
                <div>
                  <span className="text-slate-400 block text-[11px]">Cycle Length</span>
                  <span className="font-bold text-slate-900 text-sm">
                    {p.cycle_length.point.toFixed(1)}d
                  </span>
                  <span className="text-slate-400 block text-[10px]">
                    [{p.cycle_length.lower.toFixed(1)} – {p.cycle_length.upper.toFixed(1)}d]
                  </span>
                </div>

                <div>
                  <span className="text-slate-400 block text-[11px]">Est. Ovulation</span>
                  <span className="font-bold text-slate-900 text-sm">
                    Day {p.ovulation_day.point.toFixed(1)}
                  </span>
                  <span className="text-slate-400 block text-[10px]">
                    [{p.ovulation_day.lower.toFixed(1)} – {p.ovulation_day.upper.toFixed(1)}]
                  </span>
                </div>
              </div>

              <div className="mt-3 border-t border-slate-100 pt-2 flex items-center justify-between text-[11px] text-indigo-600 font-medium">
                <span>{p.feedback ? 'View Evaluation & Detail' : 'View Persisted Record'}</span>
                <ChevronRight className="h-3.5 w-3.5" />
              </div>
            </Card>
          );
        })}
      </div>

      {/* Selected Prediction Detail View */}
      {selectedPredictionId && (
        <div className="mt-6 rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h4 className="font-bold text-slate-900 text-sm">
                Persisted Prediction Detail
              </h4>
              <p className="text-xs text-slate-400">
                Loaded directly from PostgreSQL without re-running inference.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedPredictionId(null)}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {isDetailLoading ? (
            <div className="py-8 flex justify-center items-center text-slate-400">
              <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
            </div>
          ) : selectedDetail ? (
            <PredictionCard
              prediction={selectedDetail}
              title={`Persisted Prediction (ID: ${selectedDetail.id?.slice(0, 8)}...)`}
            />
          ) : null}
        </div>
      )}
    </div>
  );
};
