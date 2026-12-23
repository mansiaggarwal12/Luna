import React, { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  TrendingUp,
  BarChart3,
  Calendar,
  Activity,
  Layers,
  ArrowRight,
  Loader2,
  Info,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { getCycles } from '../api/cycles';
import type { Cycle } from '../types/cycles';

export const InsightsPage: React.FC = () => {
  const { user } = useAuth();

  const {
    data: cycles = [],
    isLoading: isCyclesLoading,
    isError: isCyclesError,
  } = useQuery<Cycle[]>({
    queryKey: ['cycles', user?.id],
    queryFn: () => {
      if (!user?.id) throw new Error('User identity required');
      return getCycles(user.id);
    },
    enabled: !!user?.id,
    staleTime: 60 * 1000,
  });

  // Sort cycles by cycle_number ascending for chronological trend visualization
  const sortedCycles = useMemo(() => {
    return [...cycles].sort((a, b) => a.cycle_number - b.cycle_number);
  }, [cycles]);

  // Compute descriptive statistics strictly from recorded cycle data
  const cycleStats = useMemo(() => {
    if (cycles.length === 0) return null;

    const lengths = cycles.map((c) => c.cycle_length);
    const sum = lengths.reduce((acc, val) => acc + val, 0);
    const avg = sum / lengths.length;
    const min = Math.min(...lengths);
    const max = Math.max(...lengths);
    const range = max - min;

    // Ovulation statistics
    const ovCycles = cycles.filter(
      (c): c is Cycle & { ovulation_day: number } =>
        c.ovulation_day !== null && c.ovulation_day !== undefined
    );
    const ovDays = ovCycles.map((c) => c.ovulation_day);
    const ovAvg = ovDays.length > 0 ? ovDays.reduce((a, b) => a + b, 0) / ovDays.length : null;
    const ovMin = ovDays.length > 0 ? Math.min(...ovDays) : null;
    const ovMax = ovDays.length > 0 ? Math.max(...ovDays) : null;

    return {
      total: cycles.length,
      average: avg,
      min,
      max,
      range,
      ovulationCount: ovCycles.length,
      ovulationAverage: ovAvg,
      ovulationMin: ovMin,
      ovulationMax: ovMax,
    };
  }, [cycles]);

  if (isCyclesLoading) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-stone-400">
        <Loader2 className="h-8 w-8 animate-spin text-indigo-600 mb-3" />
        <p className="text-sm font-medium text-stone-500">Loading cycle insights...</p>
      </div>
    );
  }

  if (isCyclesError) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-800 dark:border-rose-900/60 dark:bg-rose-950/30 dark:text-rose-300">
        <p className="font-semibold">Unable to load cycle observations for insights.</p>
        <p className="mt-1 text-xs">Please verify your connection and try refreshing.</p>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-in fade-in duration-200">
      {/* Header */}
      <div className="flex flex-col gap-1 border-b border-stone-200/80 pb-5 dark:border-slate-800">
        <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
          <TrendingUp className="h-4 w-4" />
          <span className="text-xs font-semibold uppercase tracking-wider">Descriptive Analysis</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-stone-900 dark:text-white">
          Empirical Cycle Insights
        </h1>
        <p className="text-sm text-stone-600 dark:text-slate-400 max-w-2xl">
          Descriptive summaries and longitudinal patterns derived strictly from your recorded cycle observations.
        </p>
      </div>

      {cycles.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-12 text-center shadow-xs dark:border-slate-800 dark:bg-[#151821]">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400">
            <BarChart3 className="h-6 w-6" />
          </div>
          <h3 className="mt-4 text-base font-semibold text-stone-900 dark:text-white">
            No Cycle Observations Recorded Yet
          </h3>
          <p className="mt-1 text-sm text-stone-500 dark:text-slate-400 max-w-md mx-auto">
            Mark your period dates on the interactive calendar to track cycle length trends, variability, and ovulation timing.
          </p>
          <div className="mt-6">
            <Link
              to="/calendar"
              className="inline-flex items-center gap-1.5 rounded-xl bg-stone-900 dark:bg-indigo-600 px-4 py-2.5 text-xs font-medium text-white shadow-xs hover:bg-stone-800 dark:hover:bg-indigo-700"
            >
              <span>Open Cycle Calendar</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      ) : (
        <>
          {/* Cycle Length Summary Cards */}
          {cycleStats && (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span>Recorded Cycles</span>
                  <Calendar className="h-4 w-4 text-slate-400" />
                </div>
                <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">
                  {cycleStats.total}
                </div>
                <p className="mt-1 text-[11px] text-slate-400 dark:text-slate-500">
                  Observed historical cycles
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span>Average Length</span>
                  <Activity className="h-4 w-4 text-indigo-500" />
                </div>
                <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">
                  {cycleStats.average.toFixed(1)} <span className="text-sm font-normal text-slate-500">days</span>
                </div>
                <p className="mt-1 text-[11px] text-slate-400 dark:text-slate-500">
                  Empirical sample mean
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span>Shortest / Longest</span>
                  <BarChart3 className="h-4 w-4 text-emerald-500" />
                </div>
                <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">
                  {cycleStats.min} &ndash; {cycleStats.max} <span className="text-sm font-normal text-slate-500">days</span>
                </div>
                <p className="mt-1 text-[11px] text-slate-400 dark:text-slate-500">
                  Observed extreme values
                </p>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
                <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span>Observed Range</span>
                  <Layers className="h-4 w-4 text-amber-500" />
                </div>
                <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">
                  {cycleStats.range} <span className="text-sm font-normal text-slate-500">days</span>
                </div>
                <p className="mt-1 text-[11px] text-slate-400 dark:text-slate-500">
                  Max minus min difference
                </p>
              </div>
            </div>
          )}

          {/* Chronological Cycle Length Trend Chart */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-slate-900 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 border-b border-slate-100 pb-3 dark:border-slate-800">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  Observed Cycle Length Trend
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Historical cycle duration plotted chronologically by cycle number.
                </p>
              </div>
              {cycleStats && (
                <div className="flex items-center gap-4 text-xs">
                  <div className="flex items-center gap-1.5 text-indigo-600 dark:text-indigo-400">
                    <span className="h-2.5 w-2.5 rounded-full bg-indigo-600 dark:bg-indigo-400" />
                    <span>Observed Length</span>
                  </div>
                  <div className="flex items-center gap-1.5 text-slate-400">
                    <span className="h-0.5 w-4 border-t-2 border-dashed border-slate-400" />
                    <span>Mean ({cycleStats.average.toFixed(1)}d)</span>
                  </div>
                </div>
              )}
            </div>

            {/* Responsive SVG Chart */}
            <div className="w-full overflow-x-auto py-2">
              <CycleTrendSVG cycles={sortedCycles} average={cycleStats ? cycleStats.average : 28} />
            </div>
          </div>

          {/* Ovulation Observations */}
          <div className="rounded-2xl border border-stone-200/90 bg-white p-6 shadow-xs dark:border-slate-800 dark:bg-[#151821] space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-stone-100 dark:border-slate-800">
              <h3 className="text-sm font-bold text-stone-900 dark:text-white">
                Ovulation Observations
              </h3>
              <span className="text-xs text-stone-500">
                {cycleStats?.ovulationCount ?? 0} Recorded
              </span>
            </div>

            {cycleStats && cycleStats.ovulationCount > 0 ? (
              <div className="space-y-3">
                <div className="flex justify-between py-2 border-b border-stone-100 dark:border-slate-800 text-xs">
                  <span className="text-stone-500 dark:text-slate-400">Average Observed Day</span>
                  <span className="font-semibold text-stone-800 dark:text-slate-200">
                    Day {cycleStats.ovulationAverage?.toFixed(1)}
                  </span>
                </div>
                <div className="flex justify-between py-2 border-b border-stone-100 dark:border-slate-800 text-xs">
                  <span className="text-stone-500 dark:text-slate-400">Earliest / Latest Observed</span>
                  <span className="font-semibold text-stone-800 dark:text-slate-200">
                    Day {cycleStats.ovulationMin} &ndash; Day {cycleStats.ovulationMax}
                  </span>
                </div>
                <div className="flex justify-between py-2 text-xs">
                  <span className="text-stone-500 dark:text-slate-400">Coverage</span>
                  <span className="font-semibold text-stone-800 dark:text-slate-200">
                    {((cycleStats.ovulationCount / cycleStats.total) * 100).toFixed(0)}% of cycles
                  </span>
                </div>
              </div>
            ) : (
              <div className="py-4 text-center text-xs text-stone-500 dark:text-slate-400">
                No ovulation days logged yet. You can mark an ovulation day directly inside the Calendar.
              </div>
            )}
          </div>

          {/* Non-Clinical Observational Notice */}
          <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50/50 p-4 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-400">
            <Info className="h-4 w-4 shrink-0 text-slate-500 mt-0.5" />
            <p>
              <strong>Descriptive Note:</strong> Metrics shown on this page are descriptive summaries of your recorded data. Natural cycle-to-cycle variation is mathematically standard across human menstrual cycles. LUNA does not provide fertility windows, clinical diagnosis, or medical classification.
            </p>
          </div>
        </>
      )}
    </div>
  );
};

// SVG Chronological Trend Line Component
interface CycleTrendSVGProps {
  cycles: Cycle[];
  average: number;
}

const CycleTrendSVG: React.FC<CycleTrendSVGProps> = ({ cycles, average }) => {
  if (cycles.length === 0) return null;

  const width = 700;
  const height = 240;
  const padding = { top: 30, right: 30, bottom: 40, left: 50 };

  const innerWidth = width - padding.left - padding.right;
  const innerHeight = height - padding.top - padding.bottom;

  const lengths = cycles.map((c) => c.cycle_length);
  const minVal = Math.max(15, Math.floor(Math.min(...lengths, average) - 2));
  const maxVal = Math.min(60, Math.ceil(Math.max(...lengths, average) + 2));
  const valRange = maxVal - minVal || 1;

  const getY = (val: number) => {
    return padding.top + innerHeight - ((val - minVal) / valRange) * innerHeight;
  };

  const getX = (index: number) => {
    if (cycles.length === 1) return padding.left + innerWidth / 2;
    return padding.left + (index / (cycles.length - 1)) * innerWidth;
  };

  // Build SVG path
  const points = cycles.map((c, i) => `${getX(i)},${getY(c.cycle_length)}`);
  const pathD = `M ${points.join(' L ')}`;

  const avgY = getY(average);

  // Grid line values
  const yTicks = [minVal, Math.round((minVal + maxVal) / 2), maxVal];

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="w-full h-auto max-h-64 select-none font-sans"
      aria-label={`Cycle length trend chart across ${cycles.length} recorded cycles with an average of ${average.toFixed(1)} days.`}
    >
      {/* Background horizontal grid lines */}
      {yTicks.map((tick) => {
        const y = getY(tick);
        return (
          <g key={tick}>
            <line
              x1={padding.left}
              y1={y}
              x2={width - padding.right}
              y2={y}
              stroke="currentColor"
              strokeDasharray="3 3"
              className="text-slate-200 dark:text-slate-800"
              strokeWidth="1"
            />
            <text
              x={padding.left - 8}
              y={y + 4}
              textAnchor="end"
              className="text-[10px] fill-slate-400 dark:fill-slate-500 font-medium"
            >
              {tick}d
            </text>
          </g>
        );
      })}

      {/* Average dashed reference line */}
      <line
        x1={padding.left}
        y1={avgY}
        x2={width - padding.right}
        y2={avgY}
        stroke="currentColor"
        strokeDasharray="4 4"
        className="text-slate-400 dark:text-slate-500"
        strokeWidth="1.5"
      />

      {/* Main Trend Line */}
      {cycles.length > 1 && (
        <path
          d={pathD}
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="text-indigo-600 dark:text-indigo-400"
        />
      )}

      {/* Data Dots */}
      {cycles.map((c, i) => {
        const cx = getX(i);
        const cy = getY(c.cycle_length);
        return (
          <g key={c.id ?? i} className="cursor-pointer group">
            <circle
              cx={cx}
              cy={cy}
              r="4.5"
              fill="currentColor"
              stroke="#ffffff"
              strokeWidth="2"
              className="text-indigo-600 dark:text-indigo-400 dark:stroke-slate-900"
            />
            <text
              x={cx}
              y={cy - 9}
              textAnchor="middle"
              className="text-[10px] font-bold fill-indigo-900 dark:fill-indigo-300 opacity-0 group-hover:opacity-100 transition-opacity"
            >
              {c.cycle_length}d
            </text>
            <text
              x={cx}
              y={height - padding.bottom + 16}
              textAnchor="middle"
              className="text-[10px] fill-slate-500 dark:fill-slate-400"
            >
              #{c.cycle_number}
            </text>
          </g>
        );
      })}

      {/* Axis Labels */}
      <text
        x={width / 2}
        y={height - 5}
        textAnchor="middle"
        className="text-[10px] fill-slate-400 dark:fill-slate-500 font-medium"
      >
        Cycle Number
      </text>
    </svg>
  );
};

export default InsightsPage;
