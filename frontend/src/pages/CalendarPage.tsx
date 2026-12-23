import React, { useMemo } from 'react';
import { CalendarDays, Droplets, Sparkles, RefreshCw, Activity } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { CycleCalendar } from '../features/calendar/CycleCalendar';
import { useCalendarData } from '../features/calendar/useCalendarData';
import {
  computeCurrentCycleStatus,
  computeForecastOverlay,
  diffDaysISO,
  extractRecordedPeriods,
  formatHumanDate,
  getTodayISO,
} from '../features/calendar/calendarUtils';

export const CalendarPage: React.FC = () => {
  const todayISO = useMemo(() => getTodayISO(), []);
  const { periods, cycles, predictions, generateForecastMutation } = useCalendarData();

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

  const daysUntilNextOvulation = forecast ? diffDaysISO(todayISO, forecast.nextOvulationDate) : null;
  const daysUntilNextPeriod = forecast ? diffDaysISO(todayISO, forecast.predictedPeriodStart) : null;

  return (
    <div className="space-y-5 animate-in fade-in duration-200">
      {/* Simple Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-stone-900 dark:text-white flex items-center gap-2.5">
            <CalendarDays className="h-6 w-6 text-[#C84B59]" />
            <span>Calendar</span>
          </h1>
          <p className="text-sm text-stone-500 dark:text-slate-400 mt-0.5">
            Log period days and see your next ovulation day, ovulation window, and period estimate.
          </p>
        </div>

        <Button
          type="button"
          variant="outline"
          isLoading={generateForecastMutation.isPending}
          onClick={() => generateForecastMutation.mutate()}
          className="self-start sm:self-auto text-xs py-2 px-3.5 rounded-xl"
        >
          <RefreshCw className="h-3.5 w-3.5 mr-1.5 text-indigo-600 dark:text-indigo-400" />
          {forecast ? 'Refresh Forecast' : 'Predict Dates'}
        </Button>
      </div>

      {/* Clean 3-Metric Prediction Strip right in Calendar */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="rounded-2xl border border-teal-200/80 bg-teal-50/50 px-4 py-3.5 dark:border-teal-900/50 dark:bg-teal-950/20">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-teal-700 dark:text-teal-300">
            <Sparkles className="h-3.5 w-3.5" />
            <span>Next Ovulation Day</span>
          </div>
          {forecast ? (
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-xl font-bold text-stone-900 dark:text-white">
                {formatHumanDate(forecast.nextOvulationDate, false)}
              </span>
              <span className="text-xs text-teal-700 dark:text-teal-400 tabular-nums">
                {daysUntilNextOvulation === 0
                  ? 'Today'
                  : daysUntilNextOvulation && daysUntilNextOvulation > 0
                    ? `in ${daysUntilNextOvulation}d`
                    : `Day ${forecast.ovulationPointDays.toFixed(0)}`}
              </span>
            </div>
          ) : (
            <p className="mt-1 text-xs text-stone-500 dark:text-slate-400">
              {recordedPeriods.length === 0 ? 'Mark a period first' : 'Click Predict Dates'}
            </p>
          )}
        </div>

        <div className="rounded-2xl border border-teal-200/70 bg-white px-4 py-3.5 dark:border-slate-800 dark:bg-[#151821]">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-stone-500 dark:text-slate-400">
            <Activity className="h-3.5 w-3.5 text-teal-600 dark:text-teal-400" />
            <span>Ovulation Window</span>
          </div>
          {forecast ? (
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-xl font-bold text-stone-900 dark:text-white tabular-nums">
                {forecast.ovulationWindowLength} days
              </span>
              <span className="text-xs text-stone-500 dark:text-slate-400">
                {formatHumanDate(forecast.nextFertileWindowStart, false)} – {formatHumanDate(forecast.nextFertileWindowEnd, false)}
              </span>
            </div>
          ) : (
            <p className="mt-1 text-xs text-stone-500 dark:text-slate-400">
              Estimated after period log
            </p>
          )}
        </div>

        <div className="rounded-2xl border border-stone-200/90 bg-white px-4 py-3.5 dark:border-slate-800 dark:bg-[#151821]">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-stone-500 dark:text-slate-400">
            <Droplets className="h-3.5 w-3.5 text-[#C84B59]" />
            <span>Next Period</span>
          </div>
          {forecast ? (
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-xl font-bold text-stone-900 dark:text-white">
                {formatHumanDate(forecast.predictedPeriodStart, false)}
              </span>
              <span className="text-xs text-stone-500 dark:text-slate-400 tabular-nums">
                {daysUntilNextPeriod === 0
                  ? 'Today'
                  : daysUntilNextPeriod && daysUntilNextPeriod > 0
                    ? `in ${daysUntilNextPeriod}d`
                    : cycleStatus
                      ? `Day ${cycleStatus.currentCycleDay}`
                      : ''}
              </span>
            </div>
          ) : (
            <p className="mt-1 text-xs text-stone-500 dark:text-slate-400">
              {cycleStatus ? `Cycle Day ${cycleStatus.currentCycleDay}` : 'No prediction yet'}
            </p>
          )}
        </div>
      </div>

      {/* Main Interactive Calendar */}
      <CycleCalendar />
    </div>
  );
};

export default CalendarPage;
