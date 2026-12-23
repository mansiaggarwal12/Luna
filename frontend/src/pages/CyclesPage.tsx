import React from 'react';
import { Link } from 'react-router-dom';
import { CalendarDays, Calendar } from 'lucide-react';
import { CycleHistory } from '../features/cycles/CycleHistory';

export const CyclesPage: React.FC = () => {
  return (
    <div className="space-y-8 animate-in fade-in duration-200">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-stone-200/80 pb-5 dark:border-slate-800">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
            <CalendarDays className="h-4 w-4" />
            <span className="text-xs font-semibold uppercase tracking-wider">Cycle History</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-stone-900 dark:text-white">
            Completed Cycles
          </h1>
          <p className="text-sm text-stone-600 dark:text-slate-400 max-w-2xl">
            Review your completed cycle durations. New periods logged on the Calendar automatically appear here once two consecutive periods are recorded.
          </p>
        </div>

        <Link
          to="/calendar"
          className="inline-flex items-center gap-1.5 self-start sm:self-auto rounded-xl bg-stone-900 dark:bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-stone-800 dark:hover:bg-indigo-700 transition-colors"
        >
          <Calendar className="h-3.5 w-3.5" />
          <span>Open Calendar</span>
        </Link>
      </div>

      {/* Chronological Completed Cycles List */}
      <section aria-labelledby="cycles-section-heading">
        <CycleHistory />
      </section>
    </div>
  );
};

export default CyclesPage;
