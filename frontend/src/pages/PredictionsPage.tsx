import React, { useState } from 'react';
import { Sparkles, BrainCircuit, History } from 'lucide-react';
import { PredictionGenerator } from '../features/predictions/PredictionGenerator';
import { PredictionCard } from '../features/predictions/PredictionCard';
import { PredictionHistory } from '../features/predictions/PredictionHistory';
import type { PredictionResponse } from '../types/predictions';

export const PredictionsPage: React.FC = () => {
  const [activePrediction, setActivePrediction] = useState<PredictionResponse | null>(null);

  return (
    <div className="space-y-8 animate-in fade-in duration-200">
      {/* Header */}
      <div className="flex flex-col gap-1 border-b border-slate-200/80 pb-5 dark:border-slate-800">
        <div className="flex items-center gap-2 text-indigo-600 dark:text-indigo-400">
          <BrainCircuit className="h-5 w-5" />
          <span className="text-xs font-semibold uppercase tracking-wider">Uncertainty-Aware Forecasting</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
          Statistical Cycle Predictions
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400 max-w-2xl">
          Generate participant-calibrated forecasts for your next menstrual cycle length and estimated ovulation timing with empirical conformal intervals.
        </p>
      </div>

      {/* Generator Section */}
      <section aria-labelledby="generate-prediction-heading" className="space-y-4">
        <div className="flex items-center gap-2 text-slate-800 dark:text-slate-200">
          <Sparkles className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
          <h2 id="generate-prediction-heading" className="text-lg font-bold">
            Generate New Forecast
          </h2>
        </div>
        <PredictionGenerator
          onPredictionGenerated={(pred) => setActivePrediction(pred)}
        />
      </section>

      {/* Active / Latest Prediction Detail Display */}
      {activePrediction && (
        <section aria-labelledby="active-forecast-heading" className="space-y-4">
          <div className="rounded-2xl border-2 border-indigo-200 bg-white p-6 shadow-sm dark:border-indigo-900/60 dark:bg-slate-900">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800 mb-4">
              <div className="flex items-center gap-2 text-indigo-900 dark:text-indigo-300 font-semibold text-sm">
                <Sparkles className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
                <span>Selected Forecast Record</span>
              </div>
              <span className="text-xs text-slate-500 dark:text-slate-400">
                Persisted to Database
              </span>
            </div>
            <PredictionCard
              prediction={activePrediction}
              title="Statistical Cycle Prediction Result"
            />
          </div>
        </section>
      )}

      {/* Prediction History Section */}
      <section aria-labelledby="prediction-history-heading" className="space-y-4 pt-4 border-t border-slate-200/80 dark:border-slate-800">
        <div className="flex items-center gap-2 text-slate-800 dark:text-slate-200">
          <History className="h-4 w-4 text-slate-500" />
          <h2 id="prediction-history-heading" className="text-lg font-bold">
            Forecast History & Outcome Verification
          </h2>
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Select any past forecast to review its persisted confidence bounds or record actual cycle outcomes for post-prediction feedback tracking.
        </p>
        <PredictionHistory
          onSelectPrediction={(pred) => setActivePrediction(pred)}
        />
      </section>
    </div>
  );
};

export default PredictionsPage;
