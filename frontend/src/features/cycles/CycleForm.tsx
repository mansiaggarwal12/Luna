import React, { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Info, Check } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { createCycle, updateCycle } from '../../api/cycles';
import { ApiClientError } from '../../api/client';
import { cycleFormSchema } from './cycle.types';
import type { Cycle, CycleCreateRequest, CycleUpdateRequest } from '../../types/cycles';
import { Input } from '../../components/ui/Input';
import { Button } from '../../components/ui/Button';
import { Alert } from '../../components/ui/Alert';

interface CycleFormProps {
  existingCycles?: Cycle[];
  cycleToEdit?: Cycle;
  onSuccess: () => void;
  onCancel?: () => void;
}

export const CycleForm: React.FC<CycleFormProps> = ({
  existingCycles = [],
  cycleToEdit,
  onSuccess,
  onCancel,
}) => {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  // Determine suggested next cycle number based on history
  const safeCycles = Array.isArray(existingCycles) ? existingCycles : [];
  const maxCycleNum = safeCycles.reduce(
    (max, c) => (c.cycle_number > max ? c.cycle_number : max),
    0
  );
  const defaultCycleNumber = maxCycleNum > 0 ? maxCycleNum + 1 : 1;

  const [cycleNumber, setCycleNumber] = useState<string>(
    cycleToEdit ? String(cycleToEdit.cycle_number) : String(defaultCycleNumber)
  );
  const [cycleLength, setCycleLength] = useState<string>(
    cycleToEdit ? String(cycleToEdit.cycle_length) : '28.0'
  );
  const [ovulationDay, setOvulationDay] = useState<string>(
    cycleToEdit?.ovulation_day !== null && cycleToEdit?.ovulation_day !== undefined
      ? String(cycleToEdit.ovulation_day)
      : ''
  );
  const [mensesLength, setMensesLength] = useState<string>(
    cycleToEdit?.menses_length !== null && cycleToEdit?.menses_length !== undefined
      ? String(cycleToEdit.menses_length)
      : ''
  );
  const [startDate, setStartDate] = useState<string>(cycleToEdit?.start_date || '');

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: (payload: { type: 'create'; data: CycleCreateRequest } | { type: 'update'; cycleId: string; data: CycleUpdateRequest }) => {
      if (payload.type === 'update') {
        return updateCycle(payload.cycleId, payload.data);
      }
      return createCycle(payload.data);
    },
    onSuccess: () => {
      if (user?.id) {
        queryClient.invalidateQueries({ queryKey: ['cycles', user.id] });
        queryClient.invalidateQueries({ queryKey: ['predictions', user.id] });
        queryClient.invalidateQueries({ queryKey: ['evaluation', user.id] });
      }
      onSuccess();
    },
    onError: (err: unknown) => {
      if (err instanceof ApiClientError) {
        if (err.status === 409) {
          setServerError(`Cycle #${cycleNumber} has already been logged. Please choose a different cycle number.`);
        } else if (err.status === 422) {
          setServerError(err.message || 'Observation data is outside supported quality boundaries.');
        } else if (err.status === 403) {
          setServerError('Access denied: cannot modify cycles for another user.');
        } else if (err.status === 0) {
          setServerError('Unable to connect to the LUNA server. Please check your connection.');
        } else {
          setServerError(err.message || 'Failed to save cycle. Please try again.');
        }
      } else {
        setServerError('An unexpected error occurred while saving the cycle.');
      }
    },
  });

  const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setServerError(null);
    setErrors({});

    if (!user?.id) {
      setServerError('Authenticated session required to record cycle.');
      return;
    }

    // Check duplicate cycle number warning
    const parsedCycleNum = parseInt(cycleNumber, 10);
    const isDuplicate = safeCycles.some(
      (c) => c.cycle_number === parsedCycleNum && (!cycleToEdit || c.id !== cycleToEdit.id)
    );
    if (isDuplicate) {
      setErrors((prev) => ({
        ...prev,
        cycle_number: `Cycle #${parsedCycleNum} is already in your history.`,
      }));
      return;
    }

    // Validate with Zod
    const validationResult = cycleFormSchema.safeParse({
      cycle_number: cycleNumber,
      cycle_length: cycleLength,
      ovulation_day: ovulationDay === '' ? null : ovulationDay,
      menses_length: mensesLength === '' ? null : mensesLength,
      start_date: startDate === '' ? undefined : startDate,
    });

    if (!validationResult.success) {
      const fieldErrors: Record<string, string> = {};
      for (const issue of validationResult.error.issues) {
        const path = issue.path[0]?.toString() || 'root';
        fieldErrors[path] = issue.message;
      }
      setErrors(fieldErrors);
      return;
    }

    const validData = validationResult.data;

    if (cycleToEdit) {
      mutation.mutate({
        type: 'update',
        cycleId: cycleToEdit.id,
        data: {
          cycle_number: validData.cycle_number,
          cycle_length: validData.cycle_length,
          ovulation_day:
            validData.ovulation_day !== undefined && validData.ovulation_day !== null && validData.ovulation_day !== ''
              ? Number(validData.ovulation_day)
              : null,
          menses_length:
            validData.menses_length !== undefined && validData.menses_length !== null && validData.menses_length !== ''
              ? Number(validData.menses_length)
              : null,
          start_date: validData.start_date || null,
        },
      });
    } else {
      mutation.mutate({
        type: 'create',
        data: {
          user_id: user.id,
          cycle_number: validData.cycle_number,
          cycle_length: validData.cycle_length,
          ovulation_day:
            validData.ovulation_day !== undefined && validData.ovulation_day !== null && validData.ovulation_day !== ''
              ? Number(validData.ovulation_day)
              : null,
          menses_length:
            validData.menses_length !== undefined && validData.menses_length !== null && validData.menses_length !== ''
              ? Number(validData.menses_length)
              : null,
          start_date: validData.start_date || null,
        },
      });
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-5" noValidate>
      {serverError && <Alert type="error" message={serverError} />}

      <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs text-slate-600 flex items-start gap-2">
        <Info className="h-4 w-4 text-indigo-500 mt-0.5 shrink-0" />
        <p>
          This form records a <strong>completed historical cycle</strong>. Data-quality bounds require a cycle length between 14.0 and 70.0 days.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          id="cycle_number"
          label="Cycle number"
          type="number"
          min={1}
          step={1}
          value={cycleNumber}
          onChange={(e) => setCycleNumber(e.target.value)}
          error={errors.cycle_number}
          helperText="Sequential index (e.g. 1, 2, 3)"
          disabled={mutation.isPending}
          required
        />

        <Input
          id="cycle_length"
          label="Cycle duration (days)"
          type="number"
          step="0.5"
          min={14.0}
          max={70.0}
          value={cycleLength}
          onChange={(e) => setCycleLength(e.target.value)}
          error={errors.cycle_length}
          helperText="Supported bounds: 14.0 to 70.0 days"
          disabled={mutation.isPending}
          required
        />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Input
          id="ovulation_day"
          label="Estimated ovulation day (optional)"
          type="number"
          step="0.5"
          min={5.0}
          placeholder="e.g. 14.0"
          value={ovulationDay}
          onChange={(e) => setOvulationDay(e.target.value)}
          error={errors.ovulation_day}
          helperText="Must precede cycle end by ≥ 1 day"
          disabled={mutation.isPending}
        />

        <Input
          id="menses_length"
          label="Menses duration in days (optional)"
          type="number"
          step="0.5"
          min={1.0}
          max={15.0}
          placeholder="e.g. 5.0"
          value={mensesLength}
          onChange={(e) => setMensesLength(e.target.value)}
          error={errors.menses_length}
          helperText="Bleeding duration: 1.0 to 15.0 days"
          disabled={mutation.isPending}
        />
      </div>

      <Input
        id="start_date"
        label="Cycle onset date (optional)"
        type="date"
        value={startDate}
        onChange={(e) => setStartDate(e.target.value)}
        error={errors.start_date}
        helperText="First day of menses bleeding"
        disabled={mutation.isPending}
      />

      <div className="flex items-center justify-end gap-3 pt-2">
        {onCancel && (
          <Button
            type="button"
            variant="outline"
            onClick={onCancel}
            disabled={mutation.isPending}
          >
            Cancel
          </Button>
        )}
        <Button
          type="submit"
          isLoading={mutation.isPending}
          disabled={mutation.isPending}
          className="flex items-center gap-1.5"
        >
          <Check className="h-4 w-4" />
          <span>{cycleToEdit ? 'Update Cycle' : 'Save Completed Cycle'}</span>
        </Button>
      </div>
    </form>
  );
};
