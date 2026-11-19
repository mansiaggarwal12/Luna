import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { History, Calendar, Loader2 } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { getUserFeedbacks } from '../../api/feedback';
import type { PredictionFeedbackResponse } from '../../types/feedback';
import { Card } from '../../components/ui/Card';

export const FeedbackHistory: React.FC = () => {
  const { user } = useAuth();

  const {
    data: feedbacks,
    isLoading,
    isError,
    error,
  } = useQuery<PredictionFeedbackResponse[]>({
    queryKey: ['feedbacks', user?.id],
    queryFn: () => {
      if (!user?.id) throw new Error('User identity required');
      return getUserFeedbacks(user.id);
    },
    enabled: !!user?.id,
    staleTime: 60 * 1000,
  });

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center py-6 text-slate-400">
        <Loader2 className="h-5 w-5 animate-spin text-indigo-600 mb-2" />
        <p className="text-xs text-slate-500">Loading evaluation history...</p>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
        <p className="font-semibold">Unable to load evaluation history</p>
        <p className="mt-0.5">{error instanceof Error ? error.message : 'Server error'}</p>
      </div>
    );
  }

  if (!feedbacks || feedbacks.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-5 text-center text-xs text-slate-500">
        <History className="h-6 w-6 mx-auto text-slate-400 mb-2" />
        <p className="font-semibold text-slate-700">No prediction evaluations recorded yet.</p>
        <p className="mt-1">
          When a cycle completes, record the actual outcome against its saved prediction to view statistical accuracy.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between text-xs text-slate-500">
        <div className="flex items-center gap-1.5 font-semibold text-slate-800">
          <History className="h-4 w-4 text-indigo-600" />
          <span>Evaluation History ({feedbacks.length})</span>
        </div>
        <span>Newest first</span>
      </div>

      <div className="space-y-2.5">
        {feedbacks.map((f) => {
          const dateStr = new Date(f.feedback_timestamp).toLocaleDateString(undefined, {
            month: 'short',
            day: 'numeric',
            year: 'numeric',
          });

          return (
            <Card key={f.id} className="p-3.5 text-xs bg-white border-slate-200">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Calendar className="h-4 w-4 text-indigo-600" />
                  <span className="font-bold text-slate-900">Recorded {dateStr}</span>
                </div>
                <span
                  className={`px-2 py-0.5 text-[10px] font-medium rounded-full border ${
                    f.cycle_interval_contains_actual
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : 'bg-amber-50 text-amber-700 border-amber-200'
                  }`}
                >
                  {f.cycle_interval_contains_actual
                    ? 'Cycle inside interval'
                    : 'Cycle outside interval'}
                </span>
              </div>

              <div className="mt-2.5 grid grid-cols-2 sm:grid-cols-4 gap-2 text-slate-600">
                <div>
                  <span className="text-[10px] text-slate-400 block">Observed Cycle</span>
                  <span className="font-bold text-slate-900 text-sm">
                    {f.actual_cycle_length.toFixed(1)}d
                  </span>
                </div>

                <div>
                  <span className="text-[10px] text-slate-400 block">Cycle Error</span>
                  <span className="font-semibold text-slate-800 text-sm">
                    {f.cycle_length_error > 0 ? `+${f.cycle_length_error.toFixed(1)}` : f.cycle_length_error.toFixed(1)}d
                  </span>
                </div>

                {f.actual_ovulation_day !== null && f.actual_ovulation_day !== undefined && (
                  <div>
                    <span className="text-[10px] text-slate-400 block">Observed Ovulation</span>
                    <span className="font-bold text-slate-900 text-sm">
                      Day {f.actual_ovulation_day.toFixed(1)}
                    </span>
                  </div>
                )}

                {f.ovulation_day_error !== null && f.ovulation_day_error !== undefined && (
                  <div>
                    <span className="text-[10px] text-slate-400 block">Ovulation Error</span>
                    <span className="font-semibold text-slate-800 text-sm">
                      {f.ovulation_day_error > 0 ? `+${f.ovulation_day_error.toFixed(1)}` : f.ovulation_day_error.toFixed(1)}d
                    </span>
                  </div>
                )}
              </div>

              {f.notes && (
                <div className="mt-2 pt-2 border-t border-slate-100 text-[11px] text-slate-500 italic">
                  Note: {f.notes}
                </div>
              )}
            </Card>
          );
        })}
      </div>
    </div>
  );
};
