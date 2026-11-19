import React from 'react';
import { Calendar, Clock, CheckCircle2, Droplet } from 'lucide-react';
import type { Cycle } from '../../types/cycles';
import { Card } from '../../components/ui/Card';

interface CycleCardProps {
  cycle: Cycle;
}

export const CycleCard: React.FC<CycleCardProps> = ({ cycle }) => {
  return (
    <Card className="hover:border-slate-300 transition-colors">
      <div className="flex items-start justify-between">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-slate-900 text-base">
              Cycle #{cycle.cycle_number}
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 border border-emerald-200">
              <CheckCircle2 className="h-3 w-3" />
              Completed
            </span>
          </div>
          {cycle.start_date && (
            <p className="text-xs text-slate-500 flex items-center gap-1">
              <Calendar className="h-3 w-3 text-slate-400" />
              <span>Onset: {cycle.start_date}</span>
            </p>
          )}
        </div>

        <div className="text-right">
          <span className="text-xl font-bold tracking-tight text-slate-900">
            {cycle.cycle_length}
          </span>
          <span className="text-xs font-medium text-slate-500 ml-1">days</span>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2 border-t border-slate-100 pt-3 text-xs text-slate-600">
        <div className="flex items-center gap-1.5">
          <Clock className="h-3.5 w-3.5 text-indigo-500 shrink-0" />
          <span>
            {cycle.ovulation_day !== null
              ? `Est. ovulation: Day ${cycle.ovulation_day}`
              : 'Ovulation: Not logged'}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <Droplet className="h-3.5 w-3.5 text-rose-500 shrink-0" />
          <span>
            {cycle.menses_length !== null
              ? `Menses: ${cycle.menses_length} days`
              : 'Menses: Not logged'}
          </span>
        </div>
      </div>
    </Card>
  );
};
