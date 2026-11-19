import React from 'react';
import { Layers, ShieldCheck } from 'lucide-react';
import type { JointPredictionResponse } from '../../types/predictions';
import { Card } from '../../components/ui/Card';

interface JointPredictionProps {
  prediction: JointPredictionResponse;
}

export const JointPrediction: React.FC<JointPredictionProps> = ({ prediction }) => {
  const confidencePercent = Math.round(prediction.confidence_level * 100);

  return (
    <Card className="border-indigo-100 bg-white">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-50 text-violet-600">
            <Layers className="h-4 w-4" />
          </div>
          <h3 className="text-sm font-semibold text-slate-900">
            Joint Prediction Region
          </h3>
        </div>
        <span className="rounded-full bg-violet-50 px-2 py-0.5 text-xs font-medium text-violet-700 border border-violet-200">
          {confidencePercent}% Joint Region
        </span>
      </div>

      <p className="mt-2 text-xs text-slate-500 leading-relaxed">
        Combines next-cycle duration and estimated ovulation day while enforcing the model's phase-coherence geometry.
      </p>

      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs">
          <span className="text-slate-500 block">Joint Cycle Length Range</span>
          <span className="font-semibold text-slate-800 text-sm">
            {prediction.cycle_lower.toFixed(1)} – {prediction.cycle_upper.toFixed(1)} days
          </span>
        </div>

        <div className="rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs">
          <span className="text-slate-500 block">Joint Ovulation Day Range</span>
          <span className="font-semibold text-slate-800 text-sm">
            Day {prediction.ovulation_lower.toFixed(1)} – Day {prediction.ovulation_upper.toFixed(1)}
          </span>
        </div>
      </div>

      <div className="mt-4 border-t border-slate-100 pt-3 space-y-2 text-xs text-slate-600">
        <div className="flex items-center justify-between">
          <span className="text-slate-500">Joint Region Area</span>
          <span className="font-medium text-slate-800">{prediction.area.toFixed(1)} sq days</span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-slate-500">Minimum Implied Separation</span>
          <span className="font-medium text-slate-800">
            {prediction.min_implied_luteal.toFixed(1)} days
          </span>
        </div>

        {prediction.coherence_constraint_applied && (
          <div className="mt-2 flex items-start gap-1.5 rounded-lg bg-indigo-50/50 p-2 text-indigo-900 border border-indigo-100 text-[11px]">
            <ShieldCheck className="h-3.5 w-3.5 text-indigo-600 mt-0.5 shrink-0" />
            <p>
              Phase-coherence constraint active: ensures predicted cycle length remains at least 1.0 day beyond predicted ovulation day.
            </p>
          </div>
        )}
      </div>
    </Card>
  );
};
