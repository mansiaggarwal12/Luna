import React, { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Target, Info, Loader2 } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { submitPredictionFeedback } from '../../api/feedback';
import { ApiClientError } from '../../api/client';
import { feedbackFormSchema } from './feedback.types';
import type { PredictionFeedbackResponse } from '../../types/feedback';
import { Input } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Alert } from '../../components/ui/Alert';

interface FeedbackFormProps {
  predictionId: string;
  predictedCycleLength?: number;
  predictedOvulationDay?: number;
  onSuccess: (result: PredictionFeedbackResponse) => void;
  onCancel?: () => void;
}

export const FeedbackForm: React.FC<FeedbackFormProps> = ({
  predictionId,
  predictedCycleLength,
  predictedOvulationDay,
  onSuccess,
  onCancel,
}) => {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [actualCycleLength, setActualCycleLength] = useState<string>('28.0');
  const [actualOvulationDay, setActualOvulationDay] = useState<string>('');
  const [notes, setNotes] = useState<string>('');

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: (data: {
      actual_cycle_length: number;
      actual_ovulation_day?: number | null;
      notes?: string | null;
    }) => submitPredictionFeedback(predictionId, data),
    onSuccess: (data) => {
      if (user?.id) {
        queryClient.invalidateQueries({ queryKey: ['predictions', user.id] });
        queryClient.invalidateQueries({ queryKey: ['prediction', user.id, predictionId] });
        queryClient.invalidateQueries({ queryKey: ['feedback', predictionId] });
        queryClient.invalidateQueries({ queryKey: ['feedbacks', user.id] });
        queryClient.invalidateQueries({ queryKey: ['evaluation', user.id] });
      }
      onSuccess(data);
    },
    onError: (err: unknown) => {
      if (err instanceof ApiClientError) {
        if (err.status === 409) {
          setServerError('Evaluation feedback has already been recorded for this prediction.');
        } else if (err.status === 422) {
          setServerError(err.message || 'Outcome observation is outside supported data-quality bounds.');
        } else if (err.status === 403) {
          setServerError("Access denied: cannot submit feedback for another user's prediction.");
        } else {
          setServerError(err.message || 'Failed to submit prediction feedback.');
        }
      } else if (err instanceof Error) {
        setServerError(err.message);
      } else {
        setServerError('An unexpected error occurred. Please try again.');
      }
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setServerError(null);
    setErrors({});

    const formData = {
      actual_cycle_length: actualCycleLength,
      actual_ovulation_day: actualOvulationDay || undefined,
      notes: notes.trim() || undefined,
    };

    const parseResult = feedbackFormSchema.safeParse(formData);

    if (!parseResult.success) {
      const fieldErrors: Record<string, string> = {};
      parseResult.error.issues.forEach((issue) => {
        const path = issue.path[0];
        if (path) {
          fieldErrors[path.toString()] = issue.message;
        }
      });
      setErrors(fieldErrors);
      return;
    }

    mutation.mutate({
      actual_cycle_length: Number(parseResult.data.actual_cycle_length),
      actual_ovulation_day: parseResult.data.actual_ovulation_day
        ? Number(parseResult.data.actual_ovulation_day)
        : null,
      notes: parseResult.data.notes || null,
    });
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-4 rounded-xl border border-indigo-200 bg-white p-5 shadow-sm"
      noValidate
    >
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <Target className="h-4 w-4 text-indigo-600" />
          <h4 className="font-bold text-slate-900 text-sm">
            Record Actual Completed Outcome
          </h4>
        </div>
        {predictedCycleLength !== undefined && (
          <span className="text-[11px] text-slate-500 font-medium">
            Predicted: {predictedCycleLength.toFixed(1)}d
            {predictedOvulationDay !== undefined ? ` (Ov: Day ${predictedOvulationDay.toFixed(1)})` : ''}
          </span>
        )}
      </div>

      <div className="flex items-start gap-2 rounded-lg bg-indigo-50/50 p-2.5 text-[11px] text-indigo-700">
        <Info className="h-4 w-4 shrink-0 mt-0.5 text-indigo-500" />
        <p>
          Record the actual observed duration once this cycle has concluded. The backend
          computes signed error, absolute error, and empirical interval inclusion.
        </p>
      </div>

      {serverError && (
        <Alert type="error" message={serverError} />
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {/* Actual Cycle Length */}
        <div>
          <Input
            id="actual-cycle-length"
            label="Actual Cycle Length (days)"
            type="number"
            step="0.5"
            min="14"
            max="70"
            required
            value={actualCycleLength}
            onChange={(e) => setActualCycleLength(e.target.value)}
            placeholder="e.g. 28.0"
            error={errors.actual_cycle_length}
            helperText="Application bounds: 14.0–70.0 days"
          />
        </div>

        {/* Observed Ovulation Day */}
        <div>
          <Input
            id="actual-ovulation-day"
            label="Observed Ovulation Day (optional)"
            type="number"
            step="0.5"
            min="5"
            value={actualOvulationDay}
            onChange={(e) => setActualOvulationDay(e.target.value)}
            placeholder="e.g. 14.0"
            error={errors.actual_ovulation_day}
            helperText="Observed ovulation day (≥ 5.0, must precede cycle end)"
          />
        </div>
      </div>

      {/* Notes */}
      <div>
        <Input
          id="feedback-notes"
          label="Observation Notes (optional)"
          type="text"
          maxLength={500}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Personal tracking notes (e.g. verified with LH strip test)"
          error={errors.notes}
        />
      </div>

      {/* Form Action Buttons */}
      <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
        {onCancel && (
          <Button
            type="button"
            variant="outline"
            onClick={onCancel}
            disabled={mutation.isPending}
            className="text-xs py-1.5 px-3"
          >
            Cancel
          </Button>
        )}
        <Button
          type="submit"
          disabled={mutation.isPending}
          className="text-xs py-1.5 px-4 bg-indigo-600 hover:bg-indigo-700 text-white font-medium"
        >
          {mutation.isPending ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin mr-1.5" />
              Recording Evaluation...
            </>
          ) : (
            'Submit Actual Outcome'
          )}
        </Button>
      </div>
    </form>
  );
};
