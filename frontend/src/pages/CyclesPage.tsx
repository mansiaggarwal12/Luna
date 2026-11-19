import React from 'react';
import { CalendarDays, Info } from 'lucide-react';
import { CycleHistory } from '../features/cycles/CycleHistory';

export const CyclesPage: React.FC = () => {
  return (
    <div className="space-y-8 animate-in fade-in duration-200">
      {/* Page Header */}
      <div className="flex flex-col gap-1 border-b border-slate-200/80 pb-5 dark:border-slate-800">
        <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
          <CalendarDays className="h-5 w-5" />
          <span className="text-xs font-semibold uppercase tracking-wider">Cycle Observations</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
          Recorded Cycles
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400 max-w-2xl">
          Log completed cycles to establish your empirical baseline history. LUNA requires at least one completed cycle observation to generate statistical forecasts.
        </p>
      </div>

      {/* Information Banner */}
      <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-600 shadow-xs dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-300">
        <Info className="h-4 w-4 shrink-0 text-indigo-600 dark:text-indigo-400 mt-0.5" />
        <div className="space-y-1">
          <p className="font-semibold text-slate-800 dark:text-slate-200">
            Observation Integrity & Quality Bounds
          </p>
          <p>
            Cycles are recorded in strictly sequential order. Standard quality bounds require cycle lengths between 15 and 60 days, and observed luteal / menses lengths within clinically realistic bounds.
          </p>
        </div>
      </div>

      {/* Main Cycle History and Entry Component */}
      <section aria-labelledby="cycles-section-heading">
        <CycleHistory />
      </section>
    </div>
  );
};

export default CyclesPage;
