import React from 'react';
import { Calendar, Shield } from 'lucide-react';
import type { CyclePredictionResponse } from '../../types/predictions';
import { Card } from '../../components/ui/Card';

interface CyclePredictionProps {
  prediction: CyclePredictionResponse;
}

export const CyclePrediction: React.FC<CyclePredictionProps> = ({ prediction }) => {
  const confidencePercent = Math.round(prediction.confidence_level * 100);

  return (
    <Card className="border-indigo-100 bg-white">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <Calendar className="h-4 w-4" />
          </div>
          <h3 className="text-sm font-semibold text-slate-900">
            Estimated Next Cycle Length
          </h3>
        </div>
        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 border border-slate-200">
          Maturity: {prediction.maturity_tier}
        </span>
      </div>

      <div className="mt-4 flex items-baseline gap-2">
        <span className="text-3xl font-extrabold tracking-tight text-slate-900">
          {prediction.point.toFixed(1)}
        </span>
        <span className="text-sm font-medium text-slate-500">days</span>
      </div>

      <div className="mt-4 rounded-xl border border-indigo-100 bg-indigo-50/40 p-3 space-y-1">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-indigo-950">
          <Shield className="h-3.5 w-3.5 text-indigo-600" />
          <span>{confidencePercent}% Calibrated Prediction Interval</span>
        </div>
        <p className="text-sm font-bold text-indigo-900">
          {prediction.lower.toFixed(1)} – {prediction.upper.toFixed(1)} days
        </p>
        <p className="text-[11px] text-indigo-700/80">
          Interval width: {prediction.width.toFixed(1)} days (calibrated conformal boundary)
        </p>
      </div>
    </Card>
  );
};
