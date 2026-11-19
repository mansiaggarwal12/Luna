import React from 'react';
import { CheckCircle2, AlertCircle, Calendar, Target, Clock } from 'lucide-react';
import type { PredictionFeedbackResponse } from '../../types/feedback';
import { Card } from '../../components/ui/Card';

interface FeedbackResultProps {
  feedback: PredictionFeedbackResponse;
  predictedCyclePoint?: number;
  predictedCycleInterval?: { lower: number; upper: number };
  predictedOvulationPoint?: number;
  predictedOvulationInterval?: { lower: number; upper: number };
}

export const FeedbackResult: React.FC<FeedbackResultProps> = ({
  feedback,
  predictedCyclePoint,
  predictedCycleInterval,
  predictedOvulationPoint,
  predictedOvulationInterval,
}) => {
  const recordedDate = new Date(feedback.feedback_timestamp).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });

  return (
    <Card className="border-indigo-100 bg-slate-50/60 p-5 space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-200/70 pb-3">
        <div className="flex items-center gap-2">
          <CheckCircle2 className="h-5 w-5 text-emerald-600" />
          <span className="font-bold text-slate-900 text-sm">Evaluation Recorded</span>
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
          <Clock className="h-3 w-3" />
          <span>{recordedDate}</span>
        </div>
      </div>

      {/* Cycle Length Evaluation */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1.5 font-semibold text-xs text-slate-700">
            <Calendar className="h-3.5 w-3.5 text-indigo-600" />
            <span>Cycle Length Evaluation</span>
          </div>
          <span
            className={`px-2 py-0.5 text-[11px] font-medium rounded-full border ${
              feedback.cycle_interval_contains_actual
                ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                : 'bg-amber-50 text-amber-700 border-amber-200'
            }`}
          >
            {feedback.cycle_interval_contains_actual
              ? 'Inside prediction interval'
              : 'Outside prediction interval'}
          </span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div>
            <span className="text-[11px] text-slate-400 block">Observed Outcome</span>
            <span className="text-base font-bold text-slate-900">
              {feedback.actual_cycle_length.toFixed(1)}d
            </span>
          </div>

          {predictedCyclePoint !== undefined && (
            <div>
              <span className="text-[11px] text-slate-400 block">Predicted Point</span>
              <span className="text-base font-semibold text-slate-700">
                {predictedCyclePoint.toFixed(1)}d
              </span>
              {predictedCycleInterval && (
                <span className="text-[10px] text-slate-400 block">
                  [{predictedCycleInterval.lower.toFixed(1)} – {predictedCycleInterval.upper.toFixed(1)}d]
                </span>
              )}
            </div>
          )}

          <div>
            <span className="text-[11px] text-slate-400 block">Signed Error</span>
            <span className="text-base font-semibold text-slate-800">
              {feedback.cycle_length_error > 0 ? `+${feedback.cycle_length_error.toFixed(1)}` : feedback.cycle_length_error.toFixed(1)}d
            </span>
          </div>

          <div>
            <span className="text-[11px] text-slate-400 block">Absolute Error</span>
            <span className="text-base font-bold text-slate-900">
              {feedback.cycle_absolute_error.toFixed(1)}d
            </span>
          </div>
        </div>
      </div>

      {/* Ovulation Evaluation (if logged) */}
      {feedback.actual_ovulation_day !== null && feedback.actual_ovulation_day !== undefined && (
        <div className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 font-semibold text-xs text-slate-700">
              <Target className="h-3.5 w-3.5 text-indigo-600" />
              <span>Ovulation Day Evaluation</span>
            </div>
            {feedback.ovulation_interval_contains_actual !== null && feedback.ovulation_interval_contains_actual !== undefined && (
              <span
                className={`px-2 py-0.5 text-[11px] font-medium rounded-full border ${
                  feedback.ovulation_interval_contains_actual
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-amber-50 text-amber-700 border-amber-200'
                }`}
              >
                {feedback.ovulation_interval_contains_actual
                  ? 'Inside prediction interval'
                  : 'Outside prediction interval'}
              </span>
            )}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div>
              <span className="text-[11px] text-slate-400 block">Observed Day</span>
              <span className="text-base font-bold text-slate-900">
                Day {feedback.actual_ovulation_day.toFixed(1)}
              </span>
            </div>

            {predictedOvulationPoint !== undefined && (
              <div>
                <span className="text-[11px] text-slate-400 block">Predicted Point</span>
                <span className="text-base font-semibold text-slate-700">
                  Day {predictedOvulationPoint.toFixed(1)}
                </span>
                {predictedOvulationInterval && (
                  <span className="text-[10px] text-slate-400 block">
                    [{predictedOvulationInterval.lower.toFixed(1)} – {predictedOvulationInterval.upper.toFixed(1)}]
                  </span>
                )}
              </div>
            )}

            {feedback.ovulation_day_error !== null && feedback.ovulation_day_error !== undefined && (
              <div>
                <span className="text-[11px] text-slate-400 block">Signed Error</span>
                <span className="text-base font-semibold text-slate-800">
                  {feedback.ovulation_day_error > 0 ? `+${feedback.ovulation_day_error.toFixed(1)}` : feedback.ovulation_day_error.toFixed(1)}d
                </span>
              </div>
            )}

            {feedback.ovulation_absolute_error !== null && feedback.ovulation_absolute_error !== undefined && (
              <div>
                <span className="text-[11px] text-slate-400 block">Absolute Error</span>
                <span className="text-base font-bold text-slate-900">
                  {feedback.ovulation_absolute_error.toFixed(1)}d
                </span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Notes */}
      {feedback.notes && (
        <div className="text-xs text-slate-600 bg-white rounded-lg border border-slate-200 p-3">
          <span className="font-semibold text-slate-700 block mb-0.5">Notes</span>
          <p className="text-slate-600 italic">{feedback.notes}</p>
        </div>
      )}

      {/* Neutral Scientific Notice */}
      <div className="flex items-start gap-2 text-[11px] text-slate-400 pt-1">
        <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        <p>
          Statistical evaluation comparing observed outcome with calibrated prediction intervals.
          Prediction error reflects mathematical variance and does not constitute a clinical or medical judgment.
        </p>
      </div>
    </Card>
  );
};
