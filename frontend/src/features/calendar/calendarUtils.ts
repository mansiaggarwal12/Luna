import type { Cycle } from '../../types/cycles';
import type { PeriodLog } from '../../types/periods';
import type { PredictionResponse } from '../../types/predictions';

export interface CalendarPeriodEntry {
  id: string;
  source: 'period_log' | 'legacy_cycle';
  startDate: string;
  endDate: string;
  mensesLength: number;
  completedCycleId: string | null;
  cycleNumber: number | null;
  cycleLength: number | null;
  ovulationDay: number | null;
  notes: string | null;
}

export interface ForecastOverlay {
  anchorStartDate: string;
  isAnchorConfirmed: boolean;
  predictedPeriodStart: string;
  predictedPeriodEnd: string;
  predictedWindowLower: string;
  predictedWindowUpper: string;
  predictedOvulationDate: string;
  fertileWindowStart: string;
  fertileWindowEnd: string;
  ovulationWindowLength: number;
  nextOvulationDate: string;
  nextFertileWindowStart: string;
  nextFertileWindowEnd: string;
  confidenceLevel: number;
  isFallbackOvulation: boolean;
  cyclePointDays: number;
  cycleLowerDays: number;
  cycleUpperDays: number;
  ovulationPointDays: number;
}

export interface CurrentCycleStatus {
  anchorStartDate: string;
  currentCycleDay: number;
  phase: 'Menstrual' | 'Follicular' | 'Ovulatory Window' | 'Luteal' | 'Extended Cycle';
  phaseDescription: string;
  estimatedByModel: boolean;
}

export interface CalendarDayInfo {
  iso: string;
  dayOfMonth: number;
  isCurrentMonth: boolean;
  isToday: boolean;
  recordedPeriod: CalendarPeriodEntry | null;
  isPeriodStart: boolean;
  isPeriodEnd: boolean;
  isPredictedPeriod: boolean;
  isPredictedWindow: boolean;
  recordedOvulationCycle: Cycle | null;
  isPredictedOvulation: boolean;
  isFertileWindow: boolean;
  cycleDayNumber: number | null;
  coveringCycle: Cycle | null;
}

const MONTH_NAMES = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];

const SHORT_MONTH_NAMES = [
  'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
];

export function pad2(n: number): string {
  return String(n).padStart(2, '0');
}

export function formatDateISO(year: number, month0: number, day: number): string {
  return `${year}-${pad2(month0 + 1)}-${pad2(day)}`;
}

export function getTodayISO(): string {
  const now = new Date();
  return formatDateISO(now.getFullYear(), now.getMonth(), now.getDate());
}

export function parseISODate(iso: string): { year: number; month0: number; day: number } {
  const [y, m, d] = iso.split('-').map(Number);
  return { year: y, month0: m - 1, day: d };
}

export function addDaysISO(iso: string, days: number): string {
  const { year, month0, day } = parseISODate(iso);
  const utc = new Date(Date.UTC(year, month0, day + days));
  return formatDateISO(utc.getUTCFullYear(), utc.getUTCMonth(), utc.getUTCDate());
}

export function diffDaysISO(startIso: string, endIso: string): number {
  const a = parseISODate(startIso);
  const b = parseISODate(endIso);
  const utcA = Date.UTC(a.year, a.month0, a.day);
  const utcB = Date.UTC(b.year, b.month0, b.day);
  return Math.round((utcB - utcA) / (1000 * 60 * 60 * 24));
}

export function formatHumanDate(iso: string, includeYear = true): string {
  const { year, month0, day } = parseISODate(iso);
  return includeYear
    ? `${SHORT_MONTH_NAMES[month0]} ${day}, ${year}`
    : `${SHORT_MONTH_NAMES[month0]} ${day}`;
}

export function getMonthLabel(year: number, month0: number): string {
  return `${MONTH_NAMES[month0]} ${year}`;
}

export function getMonthGrid(
  year: number,
  month0: number
): Array<{ iso: string; dayOfMonth: number; isCurrentMonth: boolean }> {
  const firstOfMonth = new Date(Date.UTC(year, month0, 1));
  const firstWeekday = firstOfMonth.getUTCDay(); // 0 = Sun ... 6 = Sat
  const daysInMonth = new Date(Date.UTC(year, month0 + 1, 0)).getUTCDate();
  const totalCells = firstWeekday + daysInMonth > 35 ? 42 : 35;

  const cells: Array<{ iso: string; dayOfMonth: number; isCurrentMonth: boolean }> = [];
  for (let i = 0; i < totalCells; i++) {
    const dayOffset = i - firstWeekday + 1;
    const utc = new Date(Date.UTC(year, month0, dayOffset));
    const cellYear = utc.getUTCFullYear();
    const cellMonth0 = utc.getUTCMonth();
    const cellDay = utc.getUTCDate();
    cells.push({
      iso: formatDateISO(cellYear, cellMonth0, cellDay),
      dayOfMonth: cellDay,
      isCurrentMonth: cellYear === year && cellMonth0 === month0,
    });
  }
  return cells;
}

/**
 * Combine persisted PeriodLog rows and legacy dated Cycle rows into a unified
 * chronological list of calendar period entries without duplication.
 */
export function extractRecordedPeriods(
  periods: PeriodLog[],
  cycles: Cycle[]
): CalendarPeriodEntry[] {
  const safePeriods = Array.isArray(periods) ? periods : [];
  const safeCycles = Array.isArray(cycles) ? cycles : [];
  const cycleMap = new Map<string, Cycle>(safeCycles.map((c) => [c.id, c]));

  const usedCycleIds = new Set<string>();
  const usedStartDates = new Set<string>();

  const entries: CalendarPeriodEntry[] = safePeriods.map((p) => {
    const linked = p.completed_cycle_id ? cycleMap.get(p.completed_cycle_id) : undefined;
    if (linked) usedCycleIds.add(linked.id);
    usedStartDates.add(p.start_date);

    return {
      id: p.id,
      source: 'period_log',
      startDate: p.start_date,
      endDate: p.end_date,
      mensesLength: p.menses_length,
      completedCycleId: p.completed_cycle_id,
      cycleNumber: linked ? linked.cycle_number : null,
      cycleLength: linked ? linked.cycle_length : null,
      ovulationDay: linked ? linked.ovulation_day : null,
      notes: p.notes,
    };
  });

  for (const c of safeCycles) {
    if (!c.start_date) continue;
    if (usedCycleIds.has(c.id) || usedStartDates.has(c.start_date)) continue;

    const len = Math.max(1, Math.min(15, Math.round(c.menses_length ?? 5)));
    entries.push({
      id: c.id,
      source: 'legacy_cycle',
      startDate: c.start_date,
      endDate: addDaysISO(c.start_date, len - 1),
      mensesLength: len,
      completedCycleId: c.id,
      cycleNumber: c.cycle_number,
      cycleLength: c.cycle_length,
      ovulationDay: c.ovulation_day,
      notes: null,
    });
  }

  return entries.sort((a, b) => a.startDate.localeCompare(b.startDate));
}

/**
 * Determine the onset anchor date of the current/most recent cycle if dated records exist.
 */
export function resolveAnchorCycleOnset(
  recordedPeriods: CalendarPeriodEntry[],
  cycles: Cycle[],
  todayISO: string
): { anchorStartDate: string; anchorMensesLength: number; isAnchorConfirmed: boolean } | null {
  if (recordedPeriods.length === 0) return null;

  const latest = recordedPeriods[recordedPeriods.length - 1];
  // If the latest recorded period does NOT yet have a completed cycle (trailing ongoing period),
  // its start date is the exact confirmed onset of the current cycle.
  if (latest.cycleLength === null) {
    return {
      anchorStartDate: latest.startDate,
      anchorMensesLength: latest.mensesLength,
      isAnchorConfirmed: true,
    };
  }

  // Otherwise, the latest entry already completed (legacy completed cycle with no newer period logged yet).
  const expectedNextOnset = addDaysISO(latest.startDate, Math.round(latest.cycleLength));
  if (todayISO >= expectedNextOnset) {
    // Past the expected end of the legacy cycle; anchor forecasts at expectedNextOnset (marked as unconfirmed)
    const mensesValues = cycles
      .map((c) => c.menses_length)
      .filter((v): v is number => v !== null && v !== undefined);
    const avgMenses =
      mensesValues.length > 0
        ? Math.round(mensesValues.reduce((a, b) => a + b, 0) / mensesValues.length)
        : 5;
    return {
      anchorStartDate: expectedNextOnset,
      anchorMensesLength: avgMenses,
      isAnchorConfirmed: false,
    };
  }

  return {
    anchorStartDate: latest.startDate,
    anchorMensesLength: latest.mensesLength,
    isAnchorConfirmed: true,
  };
}

export function computeForecastOverlay(
  latestPrediction: PredictionResponse | undefined,
  recordedPeriods: CalendarPeriodEntry[],
  cycles: Cycle[],
  todayISO: string
): ForecastOverlay | null {
  if (!latestPrediction) return null;
  const anchor = resolveAnchorCycleOnset(recordedPeriods, cycles, todayISO);
  if (!anchor) return null;

  const cyclePoint = Math.round(latestPrediction.cycle_length.point);
  const cycleLower = Math.round(latestPrediction.cycle_length.lower);
  const cycleUpper = Math.round(latestPrediction.cycle_length.upper);
  const ovPoint = Math.round(latestPrediction.ovulation_day.point);

  const mensesValues = recordedPeriods.map((p) => p.mensesLength);
  const typicalMenses =
    mensesValues.length > 0
      ? Math.max(1, Math.min(10, Math.round(mensesValues.reduce((a, b) => a + b, 0) / mensesValues.length)))
      : 5;

  const predictedPeriodStart = addDaysISO(anchor.anchorStartDate, cyclePoint);
  const predictedPeriodEnd = addDaysISO(predictedPeriodStart, typicalMenses - 1);
  const predictedWindowLower = addDaysISO(anchor.anchorStartDate, cycleLower);
  const predictedWindowUpper = addDaysISO(anchor.anchorStartDate, cycleUpper);

  const predictedOvulationDate = addDaysISO(anchor.anchorStartDate, Math.max(4, ovPoint - 1));
  const fertileWindowStart = addDaysISO(predictedOvulationDate, -4);
  const fertileWindowEnd = addDaysISO(predictedOvulationDate, 1);
  const ovulationWindowLength = diffDaysISO(fertileWindowStart, fertileWindowEnd) + 1;

  // If this cycle's estimated ovulation is already in the past, project the next cycle's ovulation date.
  const isCurrentOvulationUpcoming = predictedOvulationDate >= todayISO;
  const nextOvulationDate = isCurrentOvulationUpcoming
    ? predictedOvulationDate
    : addDaysISO(predictedPeriodStart, Math.max(4, ovPoint - 1));
  const nextFertileWindowStart = isCurrentOvulationUpcoming
    ? fertileWindowStart
    : addDaysISO(nextOvulationDate, -4);
  const nextFertileWindowEnd = isCurrentOvulationUpcoming
    ? fertileWindowEnd
    : addDaysISO(nextOvulationDate, 1);

  return {
    anchorStartDate: anchor.anchorStartDate,
    isAnchorConfirmed: anchor.isAnchorConfirmed,
    predictedPeriodStart,
    predictedPeriodEnd,
    predictedWindowLower,
    predictedWindowUpper,
    predictedOvulationDate,
    fertileWindowStart,
    fertileWindowEnd,
    ovulationWindowLength,
    nextOvulationDate,
    nextFertileWindowStart,
    nextFertileWindowEnd,
    confidenceLevel: latestPrediction.cycle_length.confidence_level,
    isFallbackOvulation: latestPrediction.ovulation_day.is_fallback,
    cyclePointDays: latestPrediction.cycle_length.point,
    cycleLowerDays: latestPrediction.cycle_length.lower,
    cycleUpperDays: latestPrediction.cycle_length.upper,
    ovulationPointDays: latestPrediction.ovulation_day.point,
  };
}

export function computeCurrentCycleStatus(
  recordedPeriods: CalendarPeriodEntry[],
  cycles: Cycle[],
  latestPrediction: PredictionResponse | undefined,
  todayISO: string
): CurrentCycleStatus | null {
  const anchor = resolveAnchorCycleOnset(recordedPeriods, cycles, todayISO);
  if (!anchor || !anchor.isAnchorConfirmed) return null;

  const day = diffDaysISO(anchor.anchorStartDate, todayISO) + 1;
  if (day < 1 || day > 70) return null;

  if (day <= anchor.anchorMensesLength) {
    return {
      anchorStartDate: anchor.anchorStartDate,
      currentCycleDay: day,
      phase: 'Menstrual',
      phaseDescription: 'Confirmed period days based on your recorded calendar dates.',
      estimatedByModel: false,
    };
  }

  if (latestPrediction) {
    const ovDay = Math.round(latestPrediction.ovulation_day.point);
    if (day >= ovDay - 4 && day <= ovDay + 1) {
      return {
        anchorStartDate: anchor.anchorStartDate,
        currentCycleDay: day,
        phase: 'Ovulatory Window',
        phaseDescription: 'Estimated fertile & ovulatory window from LUNA statistical forecasts.',
        estimatedByModel: true,
      };
    }
    if (day > ovDay + 1) {
      return {
        anchorStartDate: anchor.anchorStartDate,
        currentCycleDay: day,
        phase: 'Luteal',
        phaseDescription: 'Post-ovulatory estimated phase leading toward your next cycle.',
        estimatedByModel: true,
      };
    }
  }

  return {
    anchorStartDate: anchor.anchorStartDate,
    currentCycleDay: day,
    phase: 'Follicular',
    phaseDescription: 'Pre-ovulatory phase following recorded menses.',
    estimatedByModel: false,
  };
}

export function buildDayInfoMap(
  cells: Array<{ iso: string; dayOfMonth: number; isCurrentMonth: boolean }>,
  recordedPeriods: CalendarPeriodEntry[],
  cycles: Cycle[],
  forecast: ForecastOverlay | null,
  todayISO: string
): Map<string, CalendarDayInfo> {
  const map = new Map<string, CalendarDayInfo>();

  // Precompute user-logged ovulation dates from dated completed cycles
  const ovulationByDate = new Map<string, Cycle>();
  const datedCycles = cycles
    .filter((c): c is Cycle & { start_date: string } => Boolean(c.start_date))
    .sort((a, b) => a.start_date.localeCompare(b.start_date));

  for (const c of datedCycles) {
    if (c.ovulation_day !== null && c.ovulation_day !== undefined) {
      const ovIso = addDaysISO(c.start_date, Math.round(c.ovulation_day) - 1);
      ovulationByDate.set(ovIso, c);
    }
  }

  for (const cell of cells) {
    const { iso, dayOfMonth, isCurrentMonth } = cell;

    // 1. Check recorded period
    let matchedPeriod: CalendarPeriodEntry | null = null;
    for (const p of recordedPeriods) {
      if (iso >= p.startDate && iso <= p.endDate) {
        matchedPeriod = p;
        break;
      }
    }

    // 2. Check covering dated cycle or ongoing period for cycleDayNumber
    let cycleDayNumber: number | null = null;
    let coveringCycle: Cycle | null = null;

    for (const c of datedCycles) {
      const endIso = addDaysISO(c.start_date, Math.round(c.cycle_length) - 1);
      if (iso >= c.start_date && iso <= endIso) {
        coveringCycle = c;
        cycleDayNumber = diffDaysISO(c.start_date, iso) + 1;
        break;
      }
    }

    if (cycleDayNumber === null && recordedPeriods.length > 0) {
      const latest = recordedPeriods[recordedPeriods.length - 1];
      if (latest.cycleLength === null && iso >= latest.startDate) {
        const diff = diffDaysISO(latest.startDate, iso) + 1;
        if (diff >= 1 && diff <= 70) {
          cycleDayNumber = diff;
        }
      }
    }

    // 3. Check ML forecast overlays (never overwrite recorded period visually as confirmed)
    const isPredictedPeriod =
      forecast !== null &&
      matchedPeriod === null &&
      iso >= forecast.predictedPeriodStart &&
      iso <= forecast.predictedPeriodEnd;

    const isPredictedWindow =
      forecast !== null &&
      matchedPeriod === null &&
      iso >= forecast.predictedWindowLower &&
      iso <= forecast.predictedWindowUpper;

    const isPredictedOvulation =
      forecast !== null &&
      (iso === forecast.predictedOvulationDate || iso === forecast.nextOvulationDate);

    const isFertileWindow =
      forecast !== null &&
      matchedPeriod === null &&
      ((iso >= forecast.fertileWindowStart && iso <= forecast.fertileWindowEnd) ||
        (iso >= forecast.nextFertileWindowStart && iso <= forecast.nextFertileWindowEnd));

    map.set(iso, {
      iso,
      dayOfMonth,
      isCurrentMonth,
      isToday: iso === todayISO,
      recordedPeriod: matchedPeriod,
      isPeriodStart: matchedPeriod !== null && matchedPeriod.startDate === iso,
      isPeriodEnd: matchedPeriod !== null && matchedPeriod.endDate === iso,
      isPredictedPeriod,
      isPredictedWindow,
      recordedOvulationCycle: ovulationByDate.get(iso) || null,
      isPredictedOvulation,
      isFertileWindow,
      cycleDayNumber,
      coveringCycle,
    });
  }

  return map;
}
