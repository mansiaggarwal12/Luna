import React, { useMemo, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Calendar as CalendarIcon,
  Droplets,
  Sparkles,
  Trash2,
  Edit3,
  Check,
  X,
  AlertCircle,
  Loader2,
  RefreshCw,
  MinusCircle,
} from 'lucide-react';
import { ApiClientError } from '../../api/client';
import { Button } from '../../components/ui/Button';
import { Alert } from '../../components/ui/Alert';
import { useCalendarData } from './useCalendarData';
import {
  addDaysISO,
  buildDayInfoMap,
  computeForecastOverlay,
  diffDaysISO,
  extractRecordedPeriods,
  formatHumanDate,
  getMonthGrid,
  getMonthLabel,
  getTodayISO,
  parseISODate,
  type CalendarDayInfo,
  type CalendarPeriodEntry,
} from './calendarUtils';

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

interface CycleCalendarProps {
  compact?: boolean;
  onSynced?: (message: string) => void;
}

export const CycleCalendar: React.FC<CycleCalendarProps> = ({ compact = false, onSynced }) => {
  const todayISO = useMemo(() => getTodayISO(), []);
  const todayParsed = useMemo(() => parseISODate(todayISO), [todayISO]);

  const [viewYear, setViewYear] = useState(todayParsed.year);
  const [viewMonth0, setViewMonth0] = useState(todayParsed.month0);

  // Interaction mode: 'inspect' (default browse & inspect) or 'select' (picking period range)
  const [selectionMode, setSelectionMode] = useState<'inspect' | 'select'>('inspect');
  const [editingPeriod, setEditingPeriod] = useState<CalendarPeriodEntry | null>(null);
  const [rangeStart, setRangeStart] = useState<string | null>(null);
  const [rangeEnd, setRangeEnd] = useState<string | null>(null);
  const [hoverISO, setHoverISO] = useState<string | null>(null);

  const [inspectedISO, setInspectedISO] = useState<string>(todayISO);
  const [confirmDeletePeriod, setConfirmDeletePeriod] = useState<CalendarPeriodEntry | null>(null);
  const [feedbackBanner, setFeedbackBanner] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const {
    periods,
    cycles,
    predictions,
    isLoading,
    isError,
    error,
    refetchAll,
    createPeriodMutation,
    updatePeriodMutation,
    deletePeriodMutation,
    updateLegacyCycleMutation,
    deleteLegacyCycleMutation,
  } = useCalendarData();

  const recordedPeriods = useMemo(() => extractRecordedPeriods(periods, cycles), [periods, cycles]);
  const latestPrediction = predictions[0];
  const forecast = useMemo(
    () => computeForecastOverlay(latestPrediction, recordedPeriods, cycles, todayISO),
    [latestPrediction, recordedPeriods, cycles, todayISO]
  );

  const monthCells = useMemo(() => getMonthGrid(viewYear, viewMonth0), [viewYear, viewMonth0]);
  const dayInfoMap = useMemo(
    () => buildDayInfoMap(monthCells, recordedPeriods, cycles, forecast, todayISO),
    [monthCells, recordedPeriods, cycles, forecast, todayISO]
  );

  const inspectedDayInfo: CalendarDayInfo | undefined = useMemo(() => {
    const existing = dayInfoMap.get(inspectedISO);
    if (existing) return existing;
    const extraMap = buildDayInfoMap(
      [{ iso: inspectedISO, dayOfMonth: parseISODate(inspectedISO).day, isCurrentMonth: true }],
      recordedPeriods,
      cycles,
      forecast,
      todayISO
    );
    return extraMap.get(inspectedISO);
  }, [dayInfoMap, inspectedISO, recordedPeriods, cycles, forecast, todayISO]);

  // Compute active normalized preview range when picking start/end
  const activePreviewRange = useMemo(() => {
    if (selectionMode !== 'select' || !rangeStart) return null;
    const candidateEnd = rangeEnd || hoverISO || rangeStart;
    if (candidateEnd >= rangeStart) {
      return { start: rangeStart, end: candidateEnd };
    }
    return { start: candidateEnd, end: rangeStart };
  }, [selectionMode, rangeStart, rangeEnd, hoverISO]);

  const previewDurationDays = activePreviewRange
    ? diffDaysISO(activePreviewRange.start, activePreviewRange.end) + 1
    : 0;

  const isMutating =
    createPeriodMutation.isPending ||
    updatePeriodMutation.isPending ||
    deletePeriodMutation.isPending ||
    updateLegacyCycleMutation.isPending ||
    deleteLegacyCycleMutation.isPending;

  const goToPreviousMonth = () => {
    if (viewMonth0 === 0) {
      setViewYear((y) => y - 1);
      setViewMonth0(11);
    } else {
      setViewMonth0((m) => m - 1);
    }
  };

  const goToNextMonth = () => {
    if (viewMonth0 === 11) {
      setViewYear((y) => y + 1);
      setViewMonth0(0);
    } else {
      setViewMonth0((m) => m + 1);
    }
  };

  const goToToday = () => {
    setViewYear(todayParsed.year);
    setViewMonth0(todayParsed.month0);
    setInspectedISO(todayISO);
  };

  const startNewSelection = (initialStart?: string) => {
    setFeedbackBanner(null);
    setConfirmDeletePeriod(null);
    setEditingPeriod(null);
    setSelectionMode('select');
    setRangeStart(initialStart || null);
    setRangeEnd(null);
    setHoverISO(null);
  };

  const startEditPeriod = (entry: CalendarPeriodEntry) => {
    setFeedbackBanner(null);
    setConfirmDeletePeriod(null);
    setEditingPeriod(entry);
    setSelectionMode('select');
    setRangeStart(entry.startDate);
    setRangeEnd(entry.endDate);
    setHoverISO(null);

    const parsed = parseISODate(entry.startDate);
    setViewYear(parsed.year);
    setViewMonth0(parsed.month0);
  };

  const cancelSelection = () => {
    setSelectionMode('inspect');
    setEditingPeriod(null);
    setRangeStart(null);
    setRangeEnd(null);
    setHoverISO(null);
  };

  const handleDayClick = (cellInfo: CalendarDayInfo) => {
    setFeedbackBanner(null);
    setConfirmDeletePeriod(null);

    if (selectionMode === 'inspect') {
      setInspectedISO(cellInfo.iso);
      return;
    }

    // selectionMode === 'select'
    if (!rangeStart || (rangeStart && rangeEnd)) {
      setRangeStart(cellInfo.iso);
      setRangeEnd(null);
      return;
    }

    const start = cellInfo.iso >= rangeStart ? rangeStart : cellInfo.iso;
    const end = cellInfo.iso >= rangeStart ? cellInfo.iso : rangeStart;
    const days = diffDaysISO(start, end) + 1;

    if (days > 15) {
      setFeedbackBanner({
        type: 'error',
        text: `Selected range is ${days} days. LUNA supports period ranges between 1 and 15 days.`,
      });
      return;
    }

    setRangeStart(start);
    setRangeEnd(end);
    setInspectedISO(start);
  };

  const handleConfirmRange = async () => {
    if (!rangeStart) return;
    const finalStart = !rangeEnd || rangeEnd >= rangeStart ? rangeStart : rangeEnd;
    const finalEnd = !rangeEnd ? rangeStart : rangeEnd >= rangeStart ? rangeEnd : rangeStart;
    const days = diffDaysISO(finalStart, finalEnd) + 1;

    if (days < 1 || days > 15) {
      setFeedbackBanner({
        type: 'error',
        text: 'Period duration must be between 1 and 15 days.',
      });
      return;
    }

    try {
      if (editingPeriod) {
        if (editingPeriod.source === 'period_log') {
          const res = await updatePeriodMutation.mutateAsync({
            periodId: editingPeriod.id,
            data: { start_date: finalStart, end_date: finalEnd },
          });
          const msg = res.cycles_changed
            ? `Updated period (${formatHumanDate(finalStart, false)} – ${formatHumanDate(finalEnd, false)}) and refreshed cycle predictions.`
            : `Updated period (${formatHumanDate(finalStart, false)} – ${formatHumanDate(finalEnd, false)}).`;
          setFeedbackBanner({ type: 'success', text: msg });
          onSynced?.(msg);
        } else {
          await updateLegacyCycleMutation.mutateAsync({
            cycleId: editingPeriod.id,
            data: { start_date: finalStart, menses_length: days },
          });
          const msg = `Updated cycle period (${days} days starting ${formatHumanDate(finalStart, false)}).`;
          setFeedbackBanner({ type: 'success', text: msg });
          onSynced?.(msg);
        }
      } else {
        const res = await createPeriodMutation.mutateAsync({
          start_date: finalStart,
          end_date: finalEnd,
        });
        const msg = res.cycles_changed
          ? `Saved period (${formatHumanDate(finalStart, false)} – ${formatHumanDate(finalEnd, false)}) and updated cycle history & predictions.`
          : `Saved period (${formatHumanDate(finalStart, false)} – ${formatHumanDate(finalEnd, false)}). Log your next period when it begins to complete this cycle.`;
        setFeedbackBanner({ type: 'success', text: msg });
        onSynced?.(msg);
      }

      setInspectedISO(finalStart);
      cancelSelection();
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.message
          : 'Unable to save selected period dates. Please try again.';
      setFeedbackBanner({ type: 'error', text: msg });
    }
  };

  const handleRemoveSingleDay = async (entry: CalendarPeriodEntry, dayISO: string) => {
    setFeedbackBanner(null);
    if (entry.mensesLength <= 1) {
      setConfirmDeletePeriod(entry);
      return;
    }

    let nextStart = entry.startDate;
    let nextEnd = entry.endDate;
    if (dayISO === entry.startDate) {
      nextStart = addDaysISO(entry.startDate, 1);
    } else if (dayISO === entry.endDate) {
      nextEnd = addDaysISO(entry.endDate, -1);
    } else {
      // Middle day clicked: shorten from the end up to dayISO - 1 cleanly
      nextEnd = addDaysISO(dayISO, -1);
    }

    try {
      if (entry.source === 'period_log') {
        await updatePeriodMutation.mutateAsync({
          periodId: entry.id,
          data: { start_date: nextStart, end_date: nextEnd },
        });
      } else {
        const nextLen = diffDaysISO(nextStart, nextEnd) + 1;
        await updateLegacyCycleMutation.mutateAsync({
          cycleId: entry.id,
          data: { start_date: nextStart, menses_length: nextLen },
        });
      }
      setFeedbackBanner({
        type: 'success',
        text: `Removed ${formatHumanDate(dayISO, false)} from period record.`,
      });
    } catch (err) {
      setFeedbackBanner({
        type: 'error',
        text: err instanceof ApiClientError ? err.message : 'Unable to update period day.',
      });
    }
  };

  const handleConfirmDelete = async () => {
    if (!confirmDeletePeriod) return;
    try {
      if (confirmDeletePeriod.source === 'period_log') {
        await deletePeriodMutation.mutateAsync(confirmDeletePeriod.id);
      } else {
        await deleteLegacyCycleMutation.mutateAsync(confirmDeletePeriod.id);
      }
      setFeedbackBanner({
        type: 'success',
        text: `Deleted period record (${formatHumanDate(confirmDeletePeriod.startDate)}).`,
      });
      setConfirmDeletePeriod(null);
    } catch (err) {
      setFeedbackBanner({
        type: 'error',
        text: err instanceof ApiClientError ? err.message : 'Failed to delete period record.',
      });
    }
  };

  const handleToggleOvulation = async (cycleId: string, dayOffset1Based: number, alreadySetHere: boolean) => {
    setFeedbackBanner(null);
    try {
      await updateLegacyCycleMutation.mutateAsync({
        cycleId,
        data: { ovulation_day: alreadySetHere ? null : dayOffset1Based },
      });
      setFeedbackBanner({
        type: 'success',
        text: alreadySetHere
          ? 'Cleared recorded ovulation day.'
          : `Recorded ovulation on Cycle Day ${dayOffset1Based}.`,
      });
    } catch (err) {
      setFeedbackBanner({
        type: 'error',
        text: err instanceof ApiClientError ? err.message : 'Unable to update ovulation day.',
      });
    }
  };

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center rounded-2xl border border-stone-200/80 bg-white dark:border-slate-800 dark:bg-[#151821] py-16">
        <Loader2 className="h-7 w-7 animate-spin text-indigo-600 dark:text-indigo-400 mb-3" />
        <p className="text-sm font-medium text-stone-600 dark:text-slate-400">
          Loading your cycle calendar...
        </p>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50/70 p-6 text-sm text-rose-900 dark:border-rose-900/60 dark:bg-rose-950/30 dark:text-rose-200 space-y-3">
        <div className="flex items-center gap-2 font-semibold">
          <AlertCircle className="h-5 w-5 text-rose-600 dark:text-rose-400" />
          <span>Unable to load calendar observations</span>
        </div>
        <p className="text-xs opacity-90">
          {error instanceof Error ? error.message : 'Could not reach the LUNA server.'}
        </p>
        <Button variant="outline" onClick={refetchAll} className="text-xs py-1.5 px-3">
          <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
          Retry
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {feedbackBanner && (
        <Alert
          type={feedbackBanner.type}
          message={feedbackBanner.text}
        />
      )}

      <div className={`grid grid-cols-1 ${compact ? 'lg:grid-cols-12' : 'lg:grid-cols-12'} gap-5 items-start`}>
        {/* Left / Main Calendar Surface */}
        <div className="lg:col-span-8 rounded-3xl border border-stone-200/90 bg-white p-4 sm:p-6 shadow-xs dark:border-slate-800 dark:bg-[#151821]">
          {/* Calendar Top Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-stone-100 dark:border-slate-800/80">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={goToPreviousMonth}
                aria-label="Previous month"
                className="flex h-9 w-9 items-center justify-center rounded-xl border border-stone-200 text-stone-600 hover:bg-stone-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 transition-colors cursor-pointer"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <h2 className="min-w-[150px] text-center text-base sm:text-lg font-bold tracking-tight text-stone-900 dark:text-slate-100">
                {getMonthLabel(viewYear, viewMonth0)}
              </h2>
              <button
                type="button"
                onClick={goToNextMonth}
                aria-label="Next month"
                className="flex h-9 w-9 items-center justify-center rounded-xl border border-stone-200 text-stone-600 hover:bg-stone-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 transition-colors cursor-pointer"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={goToToday}
                className="ml-1 rounded-xl border border-stone-200 px-3 py-1.5 text-xs font-medium text-stone-600 hover:bg-stone-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 transition-colors cursor-pointer"
              >
                Today
              </button>
            </div>

            <div className="flex items-center gap-2">
              {selectionMode === 'inspect' ? (
                <Button
                  type="button"
                  onClick={() => startNewSelection()}
                  className="text-xs py-2 px-3.5 rounded-xl bg-[#C84B59] hover:bg-[#B33D4B] text-white"
                >
                  <Droplets className="h-3.5 w-3.5 mr-1.5" />
                  Mark Period
                </Button>
              ) : (
                <Button
                  type="button"
                  variant="outline"
                  onClick={cancelSelection}
                  className="text-xs py-2 px-3 rounded-xl"
                >
                  <X className="h-3.5 w-3.5 mr-1" />
                  Cancel
                </Button>
              )}
            </div>
          </div>

          {/* Interactive Guidance Banner */}
          {selectionMode === 'select' ? (
            <div className="mt-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-2xl border border-indigo-200/80 bg-indigo-50/70 px-4 py-3 dark:border-indigo-900/60 dark:bg-indigo-950/30">
              <div className="space-y-0.5">
                <p className="text-xs font-semibold text-indigo-950 dark:text-indigo-200">
                  {editingPeriod ? 'Editing Period Range' : 'Marking Period on Calendar'}
                </p>
                <p className="text-xs text-indigo-800/90 dark:text-indigo-300">
                  {!rangeStart
                    ? 'Step 1 of 2: Click the first day your period started.'
                    : !rangeEnd
                      ? `Start: ${formatHumanDate(rangeStart, false)} — Step 2 of 2: Click the last day of your period.`
                      : `Selected: ${formatHumanDate(rangeStart, false)} – ${formatHumanDate(rangeEnd, false)} (${previewDurationDays} ${previewDurationDays === 1 ? 'day' : 'days'})`}
                </p>
              </div>
              {rangeStart && (
                <div className="flex items-center gap-2 shrink-0">
                  <Button
                    type="button"
                    onClick={handleConfirmRange}
                    isLoading={isMutating}
                    disabled={previewDurationDays < 1 || previewDurationDays > 15}
                    className="text-xs py-1.5 px-3.5 rounded-xl"
                  >
                    <Check className="h-3.5 w-3.5 mr-1.5" />
                    {editingPeriod ? 'Update Period' : `Confirm (${rangeEnd ? previewDurationDays : 1}d)`}
                  </Button>
                </div>
              )}
            </div>
          ) : (
            <div className="mt-3 flex items-center justify-between text-[11px] text-stone-500 dark:text-slate-400 px-1">
              <span>Click any date for details, or use Mark Period to select bleeding days directly.</span>
              <span className="hidden sm:inline tabular-nums">
                {recordedPeriods.length} logged {recordedPeriods.length === 1 ? 'period' : 'periods'}
              </span>
            </div>
          )}

          {/* Weekday Headers */}
          <div className="mt-4 grid grid-cols-7 gap-1.5 text-center">
            {WEEKDAYS.map((day) => (
              <div
                key={day}
                className="py-1.5 text-[11px] font-semibold uppercase tracking-wider text-stone-400 dark:text-slate-500"
              >
                {day}
              </div>
            ))}
          </div>

          {/* Calendar Grid */}
          <div
            role="grid"
            aria-label={`Cycle calendar for ${getMonthLabel(viewYear, viewMonth0)}`}
            onMouseLeave={() => setHoverISO(null)}
            className="mt-1 grid grid-cols-7 gap-1.5"
          >
            {monthCells.map((cell) => {
              const info = dayInfoMap.get(cell.iso);
              if (!info) return null;

              const inPreview =
                activePreviewRange !== null &&
                cell.iso >= activePreviewRange.start &&
                cell.iso <= activePreviewRange.end;

              const isInspected = selectionMode === 'inspect' && inspectedISO === cell.iso;

              let cellStyle =
                'bg-stone-50/70 text-stone-800 hover:bg-stone-100 border-transparent dark:bg-slate-900/50 dark:text-slate-200 dark:hover:bg-slate-800/80';

              if (!info.isCurrentMonth) {
                cellStyle =
                  'bg-transparent text-stone-300 hover:bg-stone-50 border-transparent dark:text-slate-600 dark:hover:bg-slate-900/30';
              }

              if (info.isFertileWindow && info.isCurrentMonth) {
                cellStyle =
                  'bg-teal-50/90 text-teal-950 border-teal-200/70 hover:bg-teal-100/70 dark:bg-teal-950/30 dark:text-teal-200 dark:border-teal-800/50';
              }

              if (info.isPredictedPeriod) {
                cellStyle =
                  'bg-[#FDF0F2] text-[#A63846] border-dashed border-[#C84B59]/75 hover:bg-[#FCE2E6] dark:bg-[#C84B59]/15 dark:text-[#F4939E] dark:border-[#DF6472]/70';
              }

              if (info.recordedPeriod) {
                cellStyle =
                  'bg-[#C84B59] text-white border-[#B33D4B] font-semibold hover:bg-[#B8404E] shadow-xs dark:bg-[#C84B59] dark:text-white';
              }

              if (inPreview) {
                cellStyle =
                  'bg-indigo-600 text-white border-indigo-700 font-semibold shadow-xs';
              }

              return (
                <button
                  key={cell.iso}
                  type="button"
                  role="gridcell"
                  aria-label={`${formatHumanDate(cell.iso)}${info.recordedPeriod ? ', Recorded period' : ''}${info.isPredictedPeriod ? ', Predicted period' : ''}${info.isPredictedOvulation ? ', Estimated ovulation' : ''}${info.isToday ? ', Today' : ''}`}
                  aria-pressed={inPreview || isInspected}
                  onClick={() => handleDayClick(info)}
                  onMouseEnter={() => {
                    if (selectionMode === 'select' && rangeStart && !rangeEnd) {
                      setHoverISO(cell.iso);
                    }
                  }}
                  className={`relative flex flex-col items-center justify-between rounded-2xl border p-1.5 sm:p-2 min-h-[50px] sm:min-h-[62px] transition-all duration-100 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${cellStyle} ${
                    isInspected && !inPreview
                      ? 'ring-2 ring-indigo-600 ring-offset-1 dark:ring-indigo-400 dark:ring-offset-[#151821]'
                      : ''
                  } ${
                    info.isToday && !info.recordedPeriod && !inPreview
                      ? 'ring-1 ring-stone-900/40 dark:ring-slate-300/40'
                      : ''
                  }`}
                >
                  <div className="flex w-full items-center justify-between text-[11px] sm:text-xs tabular-nums">
                    <span className={info.isToday ? 'font-bold underline decoration-2 underline-offset-2' : 'font-medium'}>
                      {info.dayOfMonth}
                    </span>
                    {info.recordedOvulationCycle && (
                      <span
                        title="Logged ovulation day"
                        className="h-2 w-2 rounded-full bg-teal-600 ring-2 ring-white dark:ring-slate-900"
                      />
                    )}
                    {!info.recordedOvulationCycle && info.isPredictedOvulation && (
                      <span
                        title="Estimated ovulation day"
                        className="h-2 w-2 rounded-full border-2 border-teal-600 bg-teal-100 dark:border-teal-400 dark:bg-teal-950"
                      />
                    )}
                  </div>

                  {/* Subtle bottom dot indicators without text clutter */}
                  <div className="flex items-center gap-1 h-2">
                    {info.isToday && (
                      <span
                        className={`h-1 w-1 rounded-full ${
                          info.recordedPeriod || inPreview
                            ? 'bg-white/90'
                            : 'bg-indigo-600 dark:bg-indigo-400'
                        }`}
                      />
                    )}
                    {info.isPredictedWindow && !info.isPredictedPeriod && !info.recordedPeriod && (
                      <span
                        title="Calibrated period onset window"
                        className="h-1 w-3 rounded-full bg-[#C84B59]/40 dark:bg-[#DF6472]/50"
                      />
                    )}
                  </div>
                </button>
              );
            })}
          </div>

          {/* Harmonious Legend */}
          <div className="mt-5 pt-4 border-t border-stone-100 dark:border-slate-800/80 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] text-stone-600 dark:text-slate-400">
            <div className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-md bg-[#C84B59] inline-block" />
              <span>Recorded period</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-md border border-dashed border-[#C84B59] bg-[#FDF0F2] dark:bg-[#C84B59]/20 inline-block" />
              <span>Predicted period</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full border-2 border-teal-600 bg-teal-100 inline-block" />
              <span>Ovulation day</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-md bg-teal-100/90 border border-teal-200 dark:bg-teal-950/50 dark:border-teal-800 inline-block" />
              <span>Fertile window</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="h-3 w-3 rounded-md bg-indigo-600 inline-block" />
              <span>Selected range</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-indigo-600 inline-block" />
              <span>Today</span>
            </div>
          </div>
        </div>

        {/* Right Panel: Interactive Date Inspector */}
        <aside
          aria-label="Selected date details"
          className="lg:col-span-4 rounded-3xl border border-stone-200/90 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-[#151821] space-y-4"
        >
          <div className="flex items-start justify-between gap-2 border-b border-stone-100 pb-3.5 dark:border-slate-800">
            <div>
              <div className="flex items-center gap-2">
                <CalendarIcon className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                <span className="text-[11px] font-semibold uppercase tracking-wider text-stone-400 dark:text-slate-500">
                  Date Details
                </span>
              </div>
              <h3 className="mt-1 text-lg font-bold text-stone-900 dark:text-slate-100">
                {formatHumanDate(inspectedISO)}
              </h3>
            </div>

            <div className="flex flex-col items-end gap-1">
              {inspectedDayInfo?.isToday && (
                <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[10px] font-semibold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                  Today
                </span>
              )}
              {inspectedDayInfo?.cycleDayNumber && (
                <span className="rounded-full bg-stone-100 px-2.5 py-0.5 text-[11px] font-semibold text-stone-700 tabular-nums dark:bg-slate-800 dark:text-slate-300">
                  Cycle Day {inspectedDayInfo.cycleDayNumber}
                </span>
              )}
            </div>
          </div>

          {/* Delete Confirmation Dialog inside Inspector */}
          {confirmDeletePeriod && (
            <div className="rounded-2xl border border-rose-200 bg-rose-50/80 p-4 space-y-3 dark:border-rose-900/60 dark:bg-rose-950/30">
              <p className="text-xs font-bold text-rose-900 dark:text-rose-200">
                Remove this period record?
              </p>
              <p className="text-xs text-rose-700 dark:text-rose-300">
                Deleting {formatHumanDate(confirmDeletePeriod.startDate, false)} – {formatHumanDate(confirmDeletePeriod.endDate, false)} will recalculate any linked cycle history.
              </p>
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setConfirmDeletePeriod(null)}
                  className="text-xs py-1.5 px-3"
                >
                  Keep
                </Button>
                <Button
                  type="button"
                  variant="danger"
                  onClick={handleConfirmDelete}
                  isLoading={isMutating}
                  className="text-xs py-1.5 px-3"
                >
                  Confirm Delete
                </Button>
              </div>
            </div>
          )}

          {/* Recorded Period Status */}
          {inspectedDayInfo?.recordedPeriod ? (
            <div className="space-y-3">
              <div className="rounded-2xl border border-[#C84B59]/25 bg-[#FDF0F2]/80 p-4 dark:border-[#C84B59]/30 dark:bg-[#C84B59]/10 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#A63846] dark:text-[#F4939E]">
                    <Droplets className="h-3.5 w-3.5" />
                    Recorded Period Day
                  </span>
                  <span className="text-[11px] font-medium text-[#A63846]/80 dark:text-[#F4939E]/80 tabular-nums">
                    {inspectedDayInfo.recordedPeriod.mensesLength} days total
                  </span>
                </div>
                <p className="text-xs text-stone-700 dark:text-slate-300">
                  {formatHumanDate(inspectedDayInfo.recordedPeriod.startDate, false)} – {formatHumanDate(inspectedDayInfo.recordedPeriod.endDate, false)}
                </p>
                {inspectedDayInfo.recordedPeriod.cycleLength !== null ? (
                  <p className="text-[11px] text-stone-600 dark:text-slate-400">
                    Cycle #{inspectedDayInfo.recordedPeriod.cycleNumber} completed ({inspectedDayInfo.recordedPeriod.cycleLength} days).
                  </p>
                ) : (
                  <p className="text-[11px] text-stone-600 dark:text-slate-400">
                    Active cycle onset — next logged period will automatically measure cycle duration.
                  </p>
                )}
              </div>

              <div className="grid grid-cols-1 gap-2">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => startEditPeriod(inspectedDayInfo.recordedPeriod!)}
                  className="justify-start text-xs py-2 px-3"
                >
                  <Edit3 className="h-3.5 w-3.5 mr-2 text-indigo-600 dark:text-indigo-400" />
                  Edit Period Dates on Calendar
                </Button>

                {inspectedDayInfo.recordedPeriod.mensesLength > 1 &&
                  (inspectedDayInfo.isPeriodStart || inspectedDayInfo.isPeriodEnd) && (
                    <Button
                      type="button"
                      variant="outline"
                      disabled={isMutating}
                      onClick={() => handleRemoveSingleDay(inspectedDayInfo.recordedPeriod!, inspectedISO)}
                      className="justify-start text-xs py-2 px-3"
                    >
                      <MinusCircle className="h-3.5 w-3.5 mr-2 text-stone-500" />
                      Remove {formatHumanDate(inspectedISO, false)} Only
                    </Button>
                  )}

                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setConfirmDeletePeriod(inspectedDayInfo.recordedPeriod!)}
                  className="justify-start text-xs py-2 px-3 border-rose-200 text-rose-700 hover:bg-rose-50 dark:border-rose-900/50 dark:text-rose-400 dark:hover:bg-rose-950/30"
                >
                  <Trash2 className="h-3.5 w-3.5 mr-2" />
                  Delete Entire Period
                </Button>
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              {/* Prediction / Fertility Context */}
              {inspectedDayInfo?.isPredictedPeriod && forecast && (
                <div className="rounded-2xl border border-dashed border-[#C84B59]/50 bg-[#FDF0F2]/60 p-3.5 dark:bg-[#C84B59]/10 space-y-1">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-[#A63846] dark:text-[#F4939E]">
                    <Sparkles className="h-3.5 w-3.5" />
                    Predicted Period
                  </div>
                  <p className="text-[11px] text-stone-600 dark:text-slate-300">
                    Expected around {formatHumanDate(forecast.predictedPeriodStart, false)} ({formatHumanDate(forecast.predictedWindowLower, false)} – {formatHumanDate(forecast.predictedWindowUpper, false)}).
                  </p>
                </div>
              )}

              {inspectedDayInfo?.recordedOvulationCycle && (
                <div className="rounded-2xl border border-teal-200 bg-teal-50/70 p-3.5 dark:border-teal-900/60 dark:bg-teal-950/30 space-y-1">
                  <div className="text-xs font-bold text-teal-800 dark:text-teal-300">
                    Recorded Ovulation Day
                  </div>
                  <p className="text-[11px] text-teal-900/80 dark:text-teal-200/80">
                    Cycle #{inspectedDayInfo.recordedOvulationCycle.cycle_number} (Day {inspectedDayInfo.recordedOvulationCycle.ovulation_day}).
                  </p>
                </div>
              )}

              {!inspectedDayInfo?.recordedOvulationCycle && inspectedDayInfo?.isPredictedOvulation && forecast && (
                <div className="rounded-2xl border border-teal-200/90 bg-teal-50/60 p-3.5 dark:border-teal-900/60 dark:bg-teal-950/30 space-y-1">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-teal-800 dark:text-teal-300">
                    <Sparkles className="h-3.5 w-3.5" />
                    Predicted Ovulation Day
                  </div>
                  <p className="text-[11px] text-stone-600 dark:text-slate-300">
                    Estimated Day {Math.round(forecast.ovulationPointDays)} of cycle · {forecast.ovulationWindowLength}-day ovulation window.
                  </p>
                </div>
              )}

              {inspectedDayInfo?.isFertileWindow && !inspectedDayInfo?.isPredictedOvulation && forecast && (
                <div className="rounded-2xl border border-teal-200/70 bg-teal-50/40 p-3.5 dark:border-teal-900/50 dark:bg-teal-950/20 space-y-1">
                  <div className="text-xs font-bold text-teal-800 dark:text-teal-300">
                    Ovulation Window ({forecast.ovulationWindowLength} days)
                  </div>
                  <p className="text-[11px] text-stone-600 dark:text-slate-300">
                    {formatHumanDate(
                      inspectedDayInfo.iso >= forecast.nextFertileWindowStart &&
                        inspectedDayInfo.iso <= forecast.nextFertileWindowEnd
                        ? forecast.nextFertileWindowStart
                        : forecast.fertileWindowStart,
                      false
                    )}{' '}
                    –{' '}
                    {formatHumanDate(
                      inspectedDayInfo.iso >= forecast.nextFertileWindowStart &&
                        inspectedDayInfo.iso <= forecast.nextFertileWindowEnd
                        ? forecast.nextFertileWindowEnd
                        : forecast.fertileWindowEnd,
                      false
                    )}
                    . For tracking only.
                  </p>
                </div>
              )}

              {!inspectedDayInfo?.isPredictedPeriod &&
                !inspectedDayInfo?.isPredictedOvulation &&
                !inspectedDayInfo?.isFertileWindow &&
                !inspectedDayInfo?.recordedOvulationCycle && (
                  <p className="text-xs text-stone-500 dark:text-slate-400 leading-relaxed">
                    No period bleeding or forecast milestone falls on this day.
                  </p>
                )}

              {/* Quick Actions */}
              <div className="pt-1 space-y-2">
                <Button
                  type="button"
                  onClick={() => startNewSelection(inspectedISO)}
                  className="w-full justify-center text-xs py-2.5 bg-[#C84B59] hover:bg-[#B33D4B] text-white"
                >
                  <Droplets className="h-3.5 w-3.5 mr-1.5" />
                  Start Period on {formatHumanDate(inspectedISO, false)}
                </Button>

                {inspectedDayInfo?.coveringCycle &&
                  inspectedDayInfo.cycleDayNumber !== null &&
                  inspectedDayInfo.cycleDayNumber >= 5 &&
                  inspectedDayInfo.coveringCycle.cycle_length - inspectedDayInfo.cycleDayNumber >= 1 && (
                    <Button
                      type="button"
                      variant="outline"
                      isLoading={updateLegacyCycleMutation.isPending}
                      onClick={() =>
                        handleToggleOvulation(
                          inspectedDayInfo.coveringCycle!.id,
                          inspectedDayInfo.cycleDayNumber!,
                          !!inspectedDayInfo.recordedOvulationCycle
                        )
                      }
                      className="w-full justify-center text-xs py-2"
                    >
                      {inspectedDayInfo.recordedOvulationCycle
                        ? 'Clear Recorded Ovulation Day'
                        : `Mark as Ovulation (Day ${inspectedDayInfo.cycleDayNumber})`}
                    </Button>
                  )}
              </div>
            </div>
          )}

          {/* Short Legend Note */}
          {forecast && (
            <div className="pt-3 border-t border-stone-100 dark:border-slate-800 text-[11px] text-stone-500 dark:text-slate-400">
              Estimates are for personal tracking only — not for contraception.
            </div>
          )}
        </aside>
      </div>
    </div>
  );
};
