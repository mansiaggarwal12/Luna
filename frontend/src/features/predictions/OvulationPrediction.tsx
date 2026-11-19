import React from 'react';
import { Clock, Shield, AlertTriangle } from 'lucide-react';
import type { OvulationPredictionResponse } from '../../types/predictions';
import { Card } from '../../components/ui/Card';

interface OvulationPredictionProps {
  prediction: OvulationPredictionResponse;
}

export const OvulationPrediction: React.FC<OvulationPredictionProps> = ({ prediction }) => {
  const confidencePercent = Math.round(prediction.confidence_level * 100);

  return (
    <Card className="border-indigo-100 bg-white">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-50 text-teal-600">
            <Clock className="h-4 w-4" />
          </div>
          <h3 className="text-sm font-semibold text-slate-900">
            Estimated Ovulation Day
          </h3>
        </div>
        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 border border-slate-200">
          Maturity: {prediction.maturity_tier}
        </span>
      </div>

      <div className="mt-4 flex items-baseline gap-2">
        <span className="text-xs font-medium text-slate-500">Day</span>
        <span className="text-3xl font-extrabold tracking-tight text-slate-900">
          {prediction.point.toFixed(1)}
        </span>
      </div>

      {prediction.is_fallback && (
        <div className="mt-2 flex items-center gap-1.5 text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-lg p-2">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          <span>Population fallback applied (no historical ovulation observed).</span>
        </div>
      )}

      <div className="mt-4 rounded-xl border border-teal-100 bg-teal-50/40 p-3 space-y-1">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-teal-950">
          <Shield className="h-3.5 w-3.5 text-teal-600" />
          <span>{confidencePercent}% Calibrated Prediction Interval</span>
        </div>
        <p className="text-sm font-bold text-teal-900">
          Day {prediction.lower.toFixed(1)} – Day {prediction.upper.toFixed(1)}
        </p>
        <p className="text-[11px] text-teal-700/80">
          Interval width: {prediction.width.toFixed(1)} days (uncertainty window)
        </p>
      </div>
    </Card>
  );
};
