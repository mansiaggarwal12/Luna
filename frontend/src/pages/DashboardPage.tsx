import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Sparkles,
  BrainCircuit,
  CalendarDays,
  TrendingUp,
  Activity,
  Plus,
  ArrowRight,
  Clock,
  CheckCircle2,
  Calendar,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { getCycles } from '../api/cycles';
import { getPredictions } from '../api/predictions';
import type { Cycle } from '../types/cycles';
import type { PredictionResponse } from '../types/predictions';
import { Button } from '../components/ui/Button';
import { AppShell } from '../components/layout/AppShell';

export const DashboardPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();

  // Query cycles
  const { data: cycles = [] } = useQuery<Cycle[]>({
    queryKey: ['cycles', user?.id],
    queryFn: () => {
      if (!user?.id) throw new Error('User identity is required');
      return getCycles(user.id);
    },
    enabled: !!user?.id,
    staleTime: 60 * 1000,
  });

  // Query predictions
  const { data: predictions = [] } = useQuery<PredictionResponse[]>({
    queryKey: ['predictions', user?.id],
    queryFn: () => {
      if (!user?.id) throw new Error('User identity is required');
      return getPredictions(user.id);
    },
    enabled: !!user?.id,
    staleTime: 60 * 1000,
  });

  const safeCycles = Array.isArray(cycles) ? cycles : [];
  const safePredictions = Array.isArray(predictions) ? predictions : [];

  // Latest prediction is the first item (returned newest first)
  const latestPrediction: PredictionResponse | undefined = safePredictions[0];

  // Recent cycles (top 3, sorted descending by cycle number)
  const recentCycles = [...safeCycles]
    .sort((a, b) => b.cycle_number - a.cycle_number)
    .slice(0, 3);

  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  };

  return (
    <AppShell>
      <div className="space-y-8 animate-in fade-in duration-200">
      {/* Header Section */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200/80 pb-6 dark:border-slate-800">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
              {getGreeting()}
            </span>
            <span className="text-slate-300 dark:text-slate-700">&bull;</span>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Your LUNA overview
            </span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
            Welcome back
          </h1>
          <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-400">
            Signed in as <span className="font-semibold text-slate-900 dark:text-white">{user?.email}</span>. Completed cycle observations power your statistical cycle forecasts.
          </p>
        </div>

        {/* Quick Add Action */}
        <div className="flex items-center gap-2.5 shrink-0">
          <Button
            onClick={() => navigate('/cycles')}
            className="inline-flex items-center gap-1.5 text-xs py-2 px-3.5"
          >
            <Plus className="h-4 w-4" />
            <span>Add Cycle</span>
          </Button>
          <Button
            variant="outline"
            onClick={() => navigate('/predictions')}
            className="inline-flex items-center gap-1.5 text-xs py-2 px-3.5"
          >
            <Sparkles className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
            <span>Generate Prediction</span>
          </Button>
        </div>
      </div>

      {/* Quick Action Navigation Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Link
          to="/cycles"
          className="flex items-center gap-3 p-3.5 rounded-xl border border-slate-200 bg-white hover:border-indigo-300 hover:shadow-xs dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-800 transition-all group"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400 group-hover:scale-105 transition-transform">
            <CalendarDays className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
              Cycles
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
              {cycles.length} recorded
            </p>
          </div>
        </Link>

        <Link
          to="/predictions"
          className="flex items-center gap-3 p-3.5 rounded-xl border border-slate-200 bg-white hover:border-indigo-300 hover:shadow-xs dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-800 transition-all group"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-purple-50 text-purple-600 dark:bg-purple-950/60 dark:text-purple-400 group-hover:scale-105 transition-transform">
            <Sparkles className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
              Predictions
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
              {predictions.length} generated
            </p>
          </div>
        </Link>

        <Link
          to="/insights"
          className="flex items-center gap-3 p-3.5 rounded-xl border border-slate-200 bg-white hover:border-indigo-300 hover:shadow-xs dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-800 transition-all group"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400 group-hover:scale-105 transition-transform">
            <TrendingUp className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
              Insights
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
              Empirical trends
            </p>
          </div>
        </Link>

        <Link
          to="/evaluation"
          className="flex items-center gap-3 p-3.5 rounded-xl border border-slate-200 bg-white hover:border-indigo-300 hover:shadow-xs dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-800 transition-all group"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-amber-50 text-amber-600 dark:bg-amber-950/60 dark:text-amber-400 group-hover:scale-105 transition-transform">
            <Activity className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
              Evaluation
            </p>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
              Residual metrics
            </p>
          </div>
        </Link>
      </div>

      {/* Prediction Summary Section */}
      <section aria-labelledby="prediction-summary-heading" className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400">
              <BrainCircuit className="h-4 w-4" />
            </div>
            <h2 id="prediction-summary-heading" className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
              Statistical Cycle Inference
            </h2>
          </div>

          <Link
            to="/predictions"
            className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-700 dark:text-indigo-400"
          >
            <span>View All Predictions</span>
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>

        {latestPrediction ? (
          <div className="space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {/* Next Cycle Card */}
              <Link
                to="/predictions"
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-800 transition-all block group"
              >
                <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span className="font-semibold text-indigo-600 dark:text-indigo-400 uppercase tracking-wider text-[10px]">
                    Next Cycle Length
                  </span>
                  <span className="rounded bg-slate-100 dark:bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 dark:text-slate-300">
                    {latestPrediction.cycle_length.maturity_tier}
                  </span>
                </div>
                <div className="mt-2 flex items-baseline gap-1">
                  <span className="text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
                    {Math.round(latestPrediction.cycle_length.point)}
                  </span>
                  <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                    days ({latestPrediction.cycle_length.point.toFixed(1)})
                  </span>
                </div>
                <div className="mt-2 text-xs text-slate-600 dark:text-slate-400">
                  <span>Interval: </span>
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    [{latestPrediction.cycle_length.lower.toFixed(1)} &ndash; {latestPrediction.cycle_length.upper.toFixed(1)}]
                  </span>
                  <span className="text-[10px] text-slate-400 ml-1">
                    ({Math.round((latestPrediction.cycle_length.confidence_level ?? 0.90) * 100)}% conf)
                  </span>
                </div>
              </Link>

              {/* Estimated Ovulation Card */}
              <Link
                to="/predictions"
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-800 transition-all block group"
              >
                <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span className="font-semibold text-purple-600 dark:text-purple-400 uppercase tracking-wider text-[10px]">
                    Estimated Ovulation
                  </span>
                  <span className="rounded bg-slate-100 dark:bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 dark:text-slate-300">
                    {latestPrediction.ovulation_day.maturity_tier}
                  </span>
                </div>
                <div className="mt-2 flex items-baseline gap-1">
                  <span className="text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
                    Day {Math.round(latestPrediction.ovulation_day.point)}
                  </span>
                  <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                    ({latestPrediction.ovulation_day.point.toFixed(1)})
                  </span>
                </div>
                <div className="mt-2 text-xs text-slate-600 dark:text-slate-400">
                  <span>Interval: </span>
                  <span className="font-semibold text-slate-800 dark:text-slate-200">
                    [Day {latestPrediction.ovulation_day.lower.toFixed(1)} &ndash; {latestPrediction.ovulation_day.upper.toFixed(1)}]
                  </span>
                </div>
              </Link>

              {/* Latest Prediction Status Card */}
              <Link
                to="/predictions"
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs hover:border-indigo-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-800 transition-all block group"
              >
                <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span className="font-semibold text-slate-600 dark:text-slate-400 uppercase tracking-wider text-[10px]">
                    Latest Prediction
                  </span>
                  {latestPrediction.feedback ? (
                    <span className="flex items-center gap-1 rounded bg-emerald-50 dark:bg-emerald-950/60 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:text-emerald-300">
                      <CheckCircle2 className="h-3 w-3" />
                      Evaluated
                    </span>
                  ) : (
                    <span className="flex items-center gap-1 rounded bg-amber-50 dark:bg-amber-950/60 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-300">
                      <Clock className="h-3 w-3" />
                      Awaiting Outcome
                    </span>
                  )}
                </div>
                <div className="mt-2">
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Generated on {new Date(latestPrediction.metadata.prediction_timestamp).toLocaleDateString()}
                  </p>
                  <p className="mt-1 text-xs font-semibold text-slate-800 dark:text-slate-200">
                    Confidence: {Math.round((latestPrediction.cycle_length.confidence_level ?? 0.90) * 100)}%
                  </p>
                  <p className="mt-1 text-[11px] text-indigo-600 dark:text-indigo-400 font-medium">
                    Click to view complete details &rarr;
                  </p>
                </div>
              </Link>
            </div>

            {/* Historical count note to satisfy backwards compatibility */}
            <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400 px-1">
              <span>Historical Predictions ({predictions.length})</span>
              <span className="text-[11px] text-slate-400">
                All persisted forecasts are stored securely
              </span>
            </div>
          </div>
        ) : (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center shadow-xs dark:border-slate-800 dark:bg-slate-900/60">
            <Sparkles className="mx-auto h-8 w-8 text-indigo-500 mb-2" />
            <p className="text-sm font-semibold text-slate-900 dark:text-white">
              No Predictions Generated Yet
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
              {cycles.length > 0
                ? 'Your cycle observations are ready. Generate a statistical forecast with calibrated prediction intervals.'
                : 'Log at least one completed cycle observation below to generate your first forecast.'}
            </p>
            <div className="mt-4">
              <Button
                onClick={() => navigate('/predictions')}
                className="text-xs py-1.5 px-3.5"
              >
                Generate Prediction
              </Button>
            </div>
          </div>
        )}
      </section>

      {/* Recent Cycle Summary Section */}
      <section aria-labelledby="cycle-history-heading" className="space-y-4 pt-4 border-t border-slate-200/80 dark:border-slate-800">
        <div className="flex items-center justify-between">
          <div>
            <h2 id="cycle-history-heading" className="text-lg font-bold tracking-tight text-slate-900 dark:text-white">
              Recorded Cycle History
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Recent completed cycles. Logged observations provide empirical data for prediction shrinkage.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              onClick={() => navigate('/cycles')}
              className="text-xs py-1.5 px-3"
            >
              <span>View All Cycles ({cycles.length})</span>
              <ArrowRight className="h-3 w-3 ml-1" />
            </Button>
          </div>
        </div>

        {recentCycles.length > 0 ? (
          <div className="rounded-xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200/80 bg-slate-50/70 text-[11px] font-semibold text-slate-600 dark:border-slate-800 dark:bg-slate-800/50 dark:text-slate-400">
                  <tr>
                    <th scope="col" className="py-3 px-4">Cycle #</th>
                    <th scope="col" className="py-3 px-4">Cycle Length</th>
                    <th scope="col" className="py-3 px-4">Ovulation Day</th>
                    <th scope="col" className="py-3 px-4">Start Date</th>
                    <th scope="col" className="py-3 px-4">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80 text-slate-700 dark:text-slate-300">
                  {recentCycles.map((c) => (
                    <tr key={c.id ?? c.cycle_number} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/30 transition-colors">
                      <td className="py-3 px-4 font-bold text-slate-900 dark:text-white">
                        Cycle {c.cycle_number}
                      </td>
                      <td className="py-3 px-4 font-medium">
                        {c.cycle_length} days
                      </td>
                      <td className="py-3 px-4">
                        {c.ovulation_day ? `Day ${c.ovulation_day}` : <span className="text-slate-400">&mdash;</span>}
                      </td>
                      <td className="py-3 px-4 text-slate-500 dark:text-slate-400">
                        {c.start_date ? new Date(c.start_date).toLocaleDateString() : <span className="text-slate-400">&mdash;</span>}
                      </td>
                      <td className="py-3 px-4">
                        <span className="inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                          Completed
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {cycles.length > 3 && (
              <div className="border-t border-slate-100 bg-slate-50/40 p-3 text-center dark:border-slate-800 dark:bg-slate-900/60">
                <Link
                  to="/cycles"
                  className="text-xs font-semibold text-indigo-600 hover:text-indigo-700 dark:text-indigo-400"
                >
                  +{cycles.length - 3} older cycles in full history &rarr;
                </Link>
              </div>
            )}
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-6 text-center shadow-xs dark:border-slate-800 dark:bg-slate-900/60">
            <Calendar className="mx-auto h-7 w-7 text-slate-400 mb-2" />
            <p className="text-xs font-semibold text-slate-800 dark:text-slate-200">
              No Cycles Recorded Yet
            </p>
            <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
              Recording completed cycles allows LUNA to estimate your empirical cycle parameters and calculate shrinkage forecasts.
            </p>
            <div className="mt-3">
              <Button
                onClick={() => navigate('/cycles')}
                className="text-xs py-1 px-3"
              >
                <Plus className="h-3.5 w-3.5 mr-1" />
                <span>Add First Cycle</span>
              </Button>
            </div>
          </div>
        )}
      </section>
    </div>
  </AppShell>
  );
};

export default DashboardPage;
