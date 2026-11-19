import React from 'react';
import { Calendar, Plus } from 'lucide-react';
import { Button } from '../../components/ui/Button';

interface CycleEmptyStateProps {
  onAddCycle: () => void;
}

export const CycleEmptyState: React.FC<CycleEmptyStateProps> = ({ onAddCycle }) => {
  return (
    <div className="rounded-2xl border-2 border-dashed border-slate-200 bg-white p-8 text-center sm:p-12">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
        <Calendar className="h-6 w-6" />
      </div>
      <h3 className="mt-4 text-base font-semibold text-slate-900">
        No completed cycles yet.
      </h3>
      <p className="mt-1 text-sm text-slate-500 max-w-sm mx-auto">
        Add your first completed cycle to start building your LUNA history.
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
