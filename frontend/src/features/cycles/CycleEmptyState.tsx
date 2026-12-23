import React from 'react';
import { Calendar, Plus } from 'lucide-react';
import { Button } from '../../components/ui/Button';

interface CycleEmptyStateProps {
  onAddCycle: () => void;
}

export const CycleEmptyState: React.FC<CycleEmptyStateProps> = ({ onAddCycle }) => {
  return (
    <div className="rounded-3xl border-2 border-dashed border-stone-200 bg-white p-8 text-center sm:p-12 dark:border-slate-800 dark:bg-[#151821]">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400">
        <Calendar className="h-6 w-6" />
      </div>
      <h3 className="mt-4 text-base font-semibold text-stone-900 dark:text-white">
        No completed cycles yet.
      </h3>
      <p className="mt-1 text-sm text-stone-500 dark:text-slate-400 max-w-md mx-auto">
        Mark two or more period starts on the interactive calendar above to automatically record completed cycles, or log an earlier historical cycle manually.
      </p>
      <div className="mt-6">
        <Button onClick={onAddCycle} className="inline-flex items-center gap-1.5">
          <Plus className="h-4 w-4" />
          <span>Record First Cycle</span>
        </Button>
      </div>
    </div>
  );
};
