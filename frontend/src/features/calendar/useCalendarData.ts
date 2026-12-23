import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useAuth } from '../../hooks/useAuth';
import { getPeriods, createPeriod, updatePeriod, deletePeriod } from '../../api/periods';
import { getCycles, updateCycle, deleteCycle } from '../../api/cycles';
import { getPredictions, createPrediction } from '../../api/predictions';
import type { PeriodLog, PeriodLogCreateRequest, PeriodLogUpdateRequest, PeriodSyncResponse } from '../../types/periods';
import type { Cycle, CycleUpdateRequest } from '../../types/cycles';
import type { PredictionResponse, SupportedConfidenceLevel } from '../../types/predictions';

function getStoredConfidenceLevel(): SupportedConfidenceLevel {
  try {
    const stored = localStorage.getItem('luna_default_confidence');
    if (stored === '0.8' || stored === '0.80') return 0.8;
    if (stored === '0.95') return 0.95;
  } catch {
    // ignore storage access issues
  }
  return 0.9;
}

export function useCalendarData() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const userId = user?.id;

  const periodsQuery = useQuery<PeriodLog[]>({
    queryKey: ['periods', userId],
    queryFn: () => {
      if (!userId) throw new Error('User identity required');
      return getPeriods(userId);
    },
    enabled: !!userId,
    staleTime: 60 * 1000,
  });

  const cyclesQuery = useQuery<Cycle[]>({
    queryKey: ['cycles', userId],
    queryFn: () => {
      if (!userId) throw new Error('User identity required');
      return getCycles(userId);
    },
    enabled: !!userId,
    staleTime: 60 * 1000,
  });

  const predictionsQuery = useQuery<PredictionResponse[]>({
    queryKey: ['predictions', userId],
    queryFn: () => {
      if (!userId) throw new Error('User identity required');
      return getPredictions(userId);
    },
    enabled: !!userId,
    staleTime: 60 * 1000,
  });

  const refreshPredictionAfterCycleChange = async (cyclesCount: number) => {
    if (!userId || cyclesCount === 0) return;
    try {
      await createPrediction({
        user_id: userId,
        confidence_level: getStoredConfidenceLevel(),
      });
      await queryClient.invalidateQueries({ queryKey: ['predictions', userId] });
    } catch {
      // Non-fatal: cycles are already saved cleanly; user can trigger forecast manually on Predictions
    }
  };

  const applySyncSuccess = async (res: PeriodSyncResponse) => {
    if (!userId) return;
    queryClient.setQueryData(['periods', userId], res.periods);
    queryClient.setQueryData(['cycles', userId], res.cycles);
    await queryClient.invalidateQueries({ queryKey: ['periods', userId] });
    await queryClient.invalidateQueries({ queryKey: ['cycles', userId] });
    await queryClient.invalidateQueries({ queryKey: ['evaluation', userId] });

    if (res.cycles_changed && res.cycles.length > 0) {
      await refreshPredictionAfterCycleChange(res.cycles.length);
    }
  };

  const createPeriodMutation = useMutation({
    mutationFn: (payload: Omit<PeriodLogCreateRequest, 'user_id'>) => {
      if (!userId) throw new Error('Authentication required');
      return createPeriod({ ...payload, user_id: userId });
    },
    onSuccess: applySyncSuccess,
  });

  const updatePeriodMutation = useMutation({
    mutationFn: ({ periodId, data }: { periodId: string; data: PeriodLogUpdateRequest }) =>
      updatePeriod(periodId, data),
    onSuccess: applySyncSuccess,
  });

  const deletePeriodMutation = useMutation({
    mutationFn: (periodId: string) => deletePeriod(periodId),
    onSuccess: applySyncSuccess,
  });

  const updateLegacyCycleMutation = useMutation({
    mutationFn: ({ cycleId, data }: { cycleId: string; data: CycleUpdateRequest }) =>
      updateCycle(cycleId, data),
    onSuccess: async () => {
      if (!userId) return;
      await queryClient.invalidateQueries({ queryKey: ['cycles', userId] });
      await queryClient.invalidateQueries({ queryKey: ['evaluation', userId] });
      const latestCycles = queryClient.getQueryData<Cycle[]>(['cycles', userId]) || [];
      if (latestCycles.length > 0) {
        await refreshPredictionAfterCycleChange(latestCycles.length);
      }
    },
  });

  const deleteLegacyCycleMutation = useMutation({
    mutationFn: (cycleId: string) => deleteCycle(cycleId),
    onSuccess: async () => {
      if (!userId) return;
      await queryClient.invalidateQueries({ queryKey: ['cycles', userId] });
      await queryClient.invalidateQueries({ queryKey: ['evaluation', userId] });
    },
  });

  const generateForecastMutation = useMutation({
    mutationFn: () => {
      if (!userId) throw new Error('Authentication required');
      return createPrediction({
        user_id: userId,
        confidence_level: getStoredConfidenceLevel(),
      });
    },
    onSuccess: async () => {
      if (!userId) return;
      await queryClient.invalidateQueries({ queryKey: ['predictions', userId] });
    },
  });

  const refetchAll = () => {
    void periodsQuery.refetch();
    void cyclesQuery.refetch();
    void predictionsQuery.refetch();
  };

  return {
    periods: Array.isArray(periodsQuery.data) ? periodsQuery.data : [],
    cycles: Array.isArray(cyclesQuery.data) ? cyclesQuery.data : [],
    predictions: Array.isArray(predictionsQuery.data) ? predictionsQuery.data : [],
    isLoading: periodsQuery.isLoading || cyclesQuery.isLoading,
    isError: periodsQuery.isError || cyclesQuery.isError,
    error: periodsQuery.error || cyclesQuery.error,
    refetchAll,
    createPeriodMutation,
    updatePeriodMutation,
    deletePeriodMutation,
    updateLegacyCycleMutation,
    deleteLegacyCycleMutation,
    generateForecastMutation,
  };
}
