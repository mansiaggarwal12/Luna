import React from 'react';
import { Calendar, Clock, CheckCircle2, Droplet, Pencil, Trash2 } from 'lucide-react';
import type { Cycle } from '../../types/cycles';
import { Card } from '../../components/ui/Card';

interface CycleCardProps {
  cycle: Cycle;
  onEdit?: (cycle: Cycle) => void;
  onDelete?: (cycle: Cycle) => void;
}

export const CycleCard: React.FC<CycleCardProps> = ({ cycle, onEdit, onDelete }) => {
  return (
    <Card className="hover:border-stone-300 dark:hover:border-slate-700 transition-colors flex flex-col justify-between p-5">
      <div>
        <div className="flex items-start justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-stone-900 dark:text-white text-base">
                Cycle #{cycle.cycle_number}
              </span>
              <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2 py-0.5 text-[11px] font-medium text-teal-700 border border-teal-200/80 dark:bg-teal-950/50 dark:text-teal-300 dark:border-teal-800/60">
                <CheckCircle2 className="h-3 w-3" />
                Completed
              </span>
            </div>
            {cycle.start_date && (
              <p className="text-xs text-stone-500 dark:text-slate-400 flex items-center gap-1">
                <Calendar className="h-3 w-3 text-stone-400 dark:text-slate-500" />
                <span>Onset: {cycle.start_date}</span>
              </p>
            )}
          </div>

          <div className="text-right tabular-nums">
            <span className="text-xl font-bold tracking-tight text-stone-900 dark:text-white">
              {cycle.cycle_length}
            </span>
            <span className="text-xs font-medium text-stone-500 dark:text-slate-400 ml-1">days</span>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2 border-t border-stone-100 dark:border-slate-800 pt-3 text-xs text-stone-600 dark:text-slate-300">
          <div className="flex items-center gap-1.5">
            <Clock className="h-3.5 w-3.5 text-teal-600 dark:text-teal-400 shrink-0" />
            <span>
              {cycle.ovulation_day !== null
                ? `Est. ovulation: Day ${cycle.ovulation_day}`
                : 'Ovulation: Not logged'}
            </span>
          </div>

          <div className="flex items-center gap-1.5">
            <Droplet className="h-3.5 w-3.5 text-[#C84B59] shrink-0" />
            <span>
              {cycle.menses_length !== null
                ? `Menses: ${cycle.menses_length} days`
                : 'Menses: Not logged'}
            </span>
          </div>
        </div>
      </div>

      {(onEdit || onDelete) && (
        <div className="mt-3 flex items-center justify-end gap-1.5 border-t border-stone-100 dark:border-slate-800 pt-2.5">
          {onEdit && (
            <button
              type="button"
              onClick={() => onEdit(cycle)}
              className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium text-stone-600 hover:bg-stone-100 hover:text-stone-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-200 transition-colors cursor-pointer"
              title="Edit cycle"
            >
              <Pencil className="h-3 w-3" />
              <span>Edit</span>
            </button>
          )}
          {onDelete && (
            <button
              type="button"
              onClick={() => onDelete(cycle)}
              className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50 hover:text-rose-700 dark:text-rose-400 dark:hover:bg-rose-950/30 transition-colors cursor-pointer"
              title="Delete cycle"
            >
              <Trash2 className="h-3 w-3" />
              <span>Delete</span>
            </button>
          )}
        </div>
      )}
    </Card>
  );
};
