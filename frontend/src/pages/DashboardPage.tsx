import React, { useMemo } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Calendar as CalendarIcon,
  Droplets,
  Sparkles,
  ArrowRight,
  TrendingUp,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { Button } from '../components/ui/Button';
import { useCalendarData } from '../features/calendar/useCalendarData';
import {
  computeCurrentCycleStatus,
  computeForecastOverlay,
  diffDaysISO,
  extractRecordedPeriods,
  formatHumanDate,
  getTodayISO,
} from '../features/calendar/calendarUtils';

export const DashboardPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const todayISO = useMemo(() => getTodayISO(), []);

  const { periods, cycles, predictions } = useCalendarData();

  const recordedPeriods = useMemo(() => extractRecordedPeriods(periods, cycles), [periods, cycles]);
  const latestPrediction = predictions[0];

  const cycleStatus = useMemo(
    () => computeCurrentCycleStatus(recordedPeriods, cycles, latestPrediction, todayISO),
    [recordedPeriods, cycles, latestPrediction, todayISO]
  );

  const forecast = useMemo(
    () => computeForecastOverlay(latestPrediction, recordedPeriods, cycles, todayISO),
    [latestPrediction, recordedPeriods, cycles, todayISO]
  );

  const recentCycles = useMemo(
    () =>
      [...cycles]
        .filter((c) => typeof c.cycle_length === 'number' && typeof c.cycle_number === 'number')
        .sort((a, b) => b.cycle_number - a.cycle_number)
        .slice(0, 3),
    [cycles]
  );

  const daysUntilPeriod = forecast ? diffDaysISO(todayISO, forecast.predictedPeriodStart) : null;
  const daysUntilOvulation = forecast ? diffDaysISO(todayISO, forecast.nextOvulationDate) : null;

  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6 animate-in fade-in duration-200">
      {/* Simple Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
            {getGreeting()}
          </p>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-stone-900 dark:text-white mt-0.5">
            Welcome back
          </h1>
          <p className="text-xs text-stone-500 dark:text-slate-400 mt-0.5">{user?.email}</p>
        </div>

        <Button
          onClick={() => navigate('/calendar')}
          className="self-start sm:self-auto text-xs py-2.5 px-4 rounded-xl bg-stone-900 hover:bg-stone-800 text-white dark:bg-indigo-600 dark:hover:bg-indigo-700"
        >
          <CalendarIcon className="h-3.5 w-3.5 mr-1.5" />
          Open Calendar
        </Button>
      </div>

      {/* 3 Simple Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Current Cycle */}
        <div className="rounded-3xl border border-stone-200/90 bg-white p-6 dark:border-slate-800 dark:bg-[#151821] space-y-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-stone-400 dark:text-slate-500">
            Current Cycle
          </span>
          {cycleStatus ? (
            <>
              <div className="flex items-baseline gap-2">
                <span className="text-3xl font-bold text-stone-900 dark:text-white tabular-nums">
                  Day {cycleStatus.currentCycleDay}
                </span>
                <span className="text-sm font-semibold text-[#C84B59]">{cycleStatus.phase}</span>
              </div>
              <p className="text-xs text-stone-500 dark:text-slate-400">
                Started {formatHumanDate(cycleStatus.anchorStartDate, false)}
              </p>
            </>
          ) : (
            <p className="text-sm text-stone-500 dark:text-slate-400 pt-1">
              Mark your latest period on the Calendar to track cycle day.
            </p>
          )}
        </div>

        {/* Next Ovulation Day & Window Length */}
        <div className="rounded-3xl border border-teal-200/80 bg-teal-50/40 p-6 dark:border-teal-900/50 dark:bg-teal-950/20 space-y-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-teal-700 dark:text-teal-300 inline-flex items-center gap-1.5">
            <Sparkles className="h-3.5 w-3.5" />
            Next Ovulation
          </span>
          {forecast ? (
            <>
              <div className="flex items-baseline gap-2">
                <span className="text-3xl font-bold text-stone-900 dark:text-white">
                  {formatHumanDate(forecast.nextOvulationDate, false)}
                </span>
                {daysUntilOvulation !== null && daysUntilOvulation >= 0 && (
                  <span className="text-xs font-semibold text-teal-700 dark:text-teal-400 tabular-nums">
                    {daysUntilOvulation === 0 ? 'Today' : `in ${daysUntilOvulation}d`}
                  </span>
                )}
              </div>
              <p className="text-xs text-stone-600 dark:text-slate-300">
                Window: <strong>{forecast.ovulationWindowLength} days</strong> ({formatHumanDate(forecast.nextFertileWindowStart, false)} – {formatHumanDate(forecast.nextFertileWindowEnd, false)})
              </p>
            </>
          ) : (
            <p className="text-sm text-stone-500 dark:text-slate-400 pt-1">
              Shown in Calendar after logging a period.
            </p>
          )}
        </div>

        {/* Next Period */}
        <div className="rounded-3xl border border-stone-200/90 bg-white p-6 dark:border-slate-800 dark:bg-[#151821] space-y-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-stone-400 dark:text-slate-500 inline-flex items-center gap-1.5">
            <Droplets className="h-3.5 w-3.5 text-[#C84B59]" />
            Next Period
          </span>
          {forecast ? (
            <>
              <div className="flex items-baseline gap-2">
                <span className="text-3xl font-bold text-stone-900 dark:text-white">
                  {formatHumanDate(forecast.predictedPeriodStart, false)}
                </span>
                {daysUntilPeriod !== null && daysUntilPeriod >= 0 && (
                  <span className="text-xs font-semibold text-[#C84B59] tabular-nums">
                    {daysUntilPeriod === 0 ? 'Today' : `in ${daysUntilPeriod}d`}
                  </span>
                )}
              </div>
              <p className="text-xs text-stone-500 dark:text-slate-400">
                Range: {formatHumanDate(forecast.predictedWindowLower, false)} – {formatHumanDate(forecast.predictedWindowUpper, false)}
              </p>
            </>
          ) : (
            <p className="text-sm text-stone-500 dark:text-slate-400 pt-1">
              Log periods on the Calendar to estimate next onset.
            </p>
          )}
        </div>
      </div>

      {/* Recent Cycles */}
      <div className="rounded-3xl border border-stone-200/90 bg-white p-6 dark:border-slate-800 dark:bg-[#151821] space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold text-stone-900 dark:text-white">Recent Cycles</h2>
          <div className="flex items-center gap-4 text-xs font-semibold">
            <Link
              to="/insights"
              className="text-teal-700 hover:text-teal-800 dark:text-teal-400 inline-flex items-center gap-1"
            >
              <TrendingUp className="h-3.5 w-3.5" />
              Insights
            </Link>
            <Link
              to="/cycles"
              className="text-indigo-600 hover:text-indigo-700 dark:text-indigo-400 inline-flex items-center gap-1"
            >
              All ({cycles.length}) <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </div>

        {recentCycles.length === 0 ? (
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-2xl bg-stone-50/70 dark:bg-slate-900/50 p-4">
            <p className="text-xs text-stone-600 dark:text-slate-400">
              No completed cycles yet. Record two period starts on the Calendar to see your cycle history.
            </p>
            <Link
              to="/calendar"
              className="text-xs font-semibold text-[#C84B59] hover:underline shrink-0"
            >
              Go to Calendar →
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            {recentCycles.map((c) => (
              <div
                key={c.id}
                className="rounded-2xl border border-stone-200/80 bg-stone-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/50 space-y-1"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-bold text-stone-900 dark:text-white">
                    Cycle #{c.cycle_number}
                  </span>
                  <span className="rounded-full bg-[#FDF0F2] px-2 py-0.5 text-[11px] font-semibold text-[#A63846] dark:bg-[#C84B59]/20 dark:text-[#F4939E] tabular-nums">
                    {c.cycle_length}d
                  </span>
                </div>
                <p className="text-[11px] text-stone-500 dark:text-slate-400">
                  {c.start_date ? `Started ${formatHumanDate(c.start_date)}` : 'No start date'}
                </p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default DashboardPage;
