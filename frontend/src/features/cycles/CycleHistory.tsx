import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus, Loader2, AlertCircle, RefreshCw, Trash2, AlertTriangle } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { getCycles, deleteCycle } from '../../api/cycles';
import type { Cycle } from '../../types/cycles';
import { CycleCard } from './CycleCard';
import { CycleEmptyState } from './CycleEmptyState';
import { CycleForm } from './CycleForm';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';

export const CycleHistory: React.FC = () => {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editingCycle, setEditingCycle] = useState<Cycle | null>(null);
  const [deletingCycle, setDeletingCycle] = useState<Cycle | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const {
    data: cycles,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery<Cycle[]>({
    queryKey: ['cycles', user?.id],
    queryFn: () => {
      if (!user?.id) throw new Error('User identity is required');
      return getCycles(user.id);
    },
    enabled: !!user?.id,
    staleTime: 60 * 1000,
  });

  const deleteMutation = useMutation({
    mutationFn: (cycleId: string) => deleteCycle(cycleId),
    onSuccess: () => {
      if (user?.id) {
        queryClient.invalidateQueries({ queryKey: ['cycles', user.id] });
        queryClient.invalidateQueries({ queryKey: ['predictions', user.id] });
        queryClient.invalidateQueries({ queryKey: ['evaluation', user.id] });
      }
      setDeletingCycle(null);
      setDeleteError(null);
    },
    onError: (err: Error) => {
      setDeleteError(err.message || 'Failed to delete cycle.');
    },
  });

  const handleDeleteConfirm = () => {
    if (!deletingCycle) return;
    deleteMutation.mutate(deletingCycle.id);
  };

  return (
    <div className="space-y-6">
      {/* Header and Actions */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900">
            Recorded Cycle History
          </h2>
          <p className="text-xs text-slate-500">
            Completed historical observations used for shrinkage and statistical interval calibration.
          </p>
        </div>

        {!isFormOpen && !editingCycle && (
          <Button
            onClick={() => {
              setIsFormOpen(true);
              setEditingCycle(null);
            }}
            className="inline-flex items-center gap-1.5 shrink-0 self-start sm:self-auto"
          >
            <Plus className="h-4 w-4" />
            <span>Add Completed Cycle</span>
          </Button>
        )}
      </div>

      {/* Cycle Creation Form (Expandable) */}
      {isFormOpen && (
        <Card className="border-indigo-200 bg-indigo-50/20 shadow-sm">
          <div className="mb-4 flex items-center justify-between border-b border-slate-200/80 pb-3">
            <h3 className="font-semibold text-slate-900 text-sm">
              Record Completed Menstrual Cycle
            </h3>
            <span className="text-xs text-slate-500">Historical Observation</span>
          </div>
          <CycleForm
            existingCycles={cycles || []}
            onSuccess={() => setIsFormOpen(false)}
            onCancel={() => setIsFormOpen(false)}
          />
        </Card>
      )}

      {/* Cycle Edit Form */}
      {editingCycle && (
        <Card className="border-indigo-300 bg-indigo-50/30 shadow-sm">
          <div className="mb-4 flex items-center justify-between border-b border-slate-200/80 pb-3">
            <h3 className="font-semibold text-slate-900 text-sm">
              Edit Completed Cycle #{editingCycle.cycle_number}
            </h3>
            <span className="text-xs text-indigo-600 font-medium">Updating History</span>
          </div>
          <CycleForm
            existingCycles={cycles || []}
            cycleToEdit={editingCycle}
            onSuccess={() => setEditingCycle(null)}
            onCancel={() => setEditingCycle(null)}
          />
        </Card>
      )}

      {/* Delete Confirmation Modal / Banner */}
      {deletingCycle && (
        <div className="rounded-xl border border-rose-300 bg-rose-50/80 p-4 shadow-sm animate-in fade-in duration-200">
          <div className="flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
            <div className="flex-1 space-y-2">
              <h4 className="text-sm font-semibold text-rose-900">
                Confirm Deletion of Cycle #{deletingCycle.cycle_number}
              </h4>
              <p className="text-xs text-rose-700">
                Are you sure you want to permanently delete this cycle observation ({deletingCycle.cycle_length} days)? Any future predictions will adapt without this observation.
              </p>
              {deleteError && (
                <p className="text-xs font-semibold text-rose-800">{deleteError}</p>
              )}
              <div className="flex items-center gap-2 pt-1">
                <Button
                  variant="outline"
                  onClick={() => {
                    setDeletingCycle(null);
                    setDeleteError(null);
                  }}
                  disabled={deleteMutation.isPending}
                  className="bg-white text-xs py-1.5 px-3"
                >
                  Cancel
                </Button>
                <Button
                  onClick={handleDeleteConfirm}
                  isLoading={deleteMutation.isPending}
                  disabled={deleteMutation.isPending}
                  className="bg-rose-600 hover:bg-rose-700 text-white text-xs py-1.5 px-3"
                >
                  <Trash2 className="h-3.5 w-3.5 mr-1" />
                  Delete Cycle
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Loading State */}
      {isLoading && (
        <div className="flex flex-col items-center justify-center py-12 text-slate-400">
          <Loader2 className="h-7 w-7 animate-spin text-indigo-600 mb-2" />
          <p className="text-sm font-medium text-slate-600">Loading cycle history...</p>
        </div>
      )}

      {/* Error State */}
      {isError && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="h-5 w-5 text-rose-600 shrink-0 mt-0.5" />
            <div className="flex-1">
              <p className="font-medium text-rose-900">Unable to load cycle observations</p>
              <p className="text-xs text-rose-700 mt-0.5">
                {error instanceof Error ? error.message : 'A server error occurred while retrieving cycle history.'}
              </p>
              <div className="mt-3">
                <Button
                  variant="outline"
                  onClick={() => refetch()}
                  className="inline-flex items-center gap-1 text-xs py-1 px-2.5 bg-white"
                >
                  <RefreshCw className="h-3 w-3" />
                  <span>Retry</span>
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Empty State */}
      {!isLoading && !isError && (!cycles || cycles.length === 0) && !isFormOpen && !editingCycle && (
        <CycleEmptyState onAddCycle={() => setIsFormOpen(true)} />
      )}

      {/* Chronological List of Cycles */}
      {!isLoading && !isError && cycles && cycles.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center justify-between text-xs text-slate-500 px-1">
            <span>
              {cycles.length} {cycles.length === 1 ? 'cycle' : 'cycles'} recorded
            </span>
            <span>Sorted chronologically</span>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {cycles.map((cycle) => (
              <CycleCard
                key={cycle.id}
                cycle={cycle}
                onEdit={(c) => {
                  setEditingCycle(c);
                  setIsFormOpen(false);
                }}
                onDelete={(c) => {
                  setDeletingCycle(c);
                  setDeleteError(null);
                }}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
