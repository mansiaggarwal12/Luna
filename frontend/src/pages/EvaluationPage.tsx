import React from 'react';
import { Activity, ShieldCheck, HelpCircle } from 'lucide-react';
import { EvaluationDashboard } from '../features/evaluation';

export const EvaluationPage: React.FC = () => {
  return (
    <div className="space-y-8 animate-in fade-in duration-200">
      {/* Header */}
      <div className="flex flex-col gap-1 border-b border-slate-200/80 pb-5 dark:border-slate-800">
        <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
          <Activity className="h-5 w-5" />
          <span className="text-xs font-semibold uppercase tracking-wider">Residual Analysis</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
          Model Evaluation & Performance
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400 max-w-2xl">
          Statistical audit of past forecasts compared against recorded actual cycle outcomes. Quantifies empirical prediction accuracy, interval calibration, and systematic bias.
        </p>
      </div>

      {/* Explanation of Error Conventions & Statistical Distinction */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="flex items-start gap-3 rounded-xl border border-indigo-100 bg-indigo-50/40 p-4 text-xs text-indigo-950 dark:border-indigo-900/50 dark:bg-indigo-950/20 dark:text-indigo-200">
          <ShieldCheck className="h-4 w-4 shrink-0 text-indigo-600 dark:text-indigo-400 mt-0.5" />
          <div className="space-y-1">
            <p className="font-semibold">Prediction Performance vs. Health Metrics</p>
            <p className="text-indigo-900/80 dark:text-indigo-300/80">
              Evaluation metrics evaluate the accuracy of mathematical models on your recorded cycles. They do not evaluate biological health, fertility status, or medical effectiveness.
            </p>
          </div>
        </div>

        <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
          <HelpCircle className="h-4 w-4 shrink-0 text-slate-500 mt-0.5" />
          <div className="space-y-1">
            <p className="font-semibold text-slate-800 dark:text-slate-200">
              Signed Error Convention
            </p>
            <p>
              Calculated as <code className="font-mono font-bold">actual - predicted</code>. A <strong>positive error</strong> indicates the observed cycle was longer than predicted; a <strong>negative error</strong> indicates it was shorter.
            </p>
          </div>
        </div>
      </div>

      {/* Main Evaluation Dashboard Component */}
      <section aria-labelledby="evaluation-dashboard-heading">
        <EvaluationDashboard />
      </section>
    </div>
  );
};

export default EvaluationPage;
