import React from 'react';
import { BarChart3, Info } from 'lucide-react';
import type { EvaluatedDataPoint } from '../../types/evaluation';
import { Card } from '../../components/ui/Card';

interface ErrorDistributionProps {
  dataPoints: EvaluatedDataPoint[];
}

export const ErrorDistribution: React.FC<ErrorDistributionProps> = ({ dataPoints }) => {
  if (!dataPoints || dataPoints.length === 0) {
    return null;
  }

  // Define bins: [0, 1), [1, 2), [2, 3), [3, 4), [4, Infinity)
  const bins = [
    { label: '0 – 1.0d', count: 0, min: 0, max: 1.0 },
    { label: '1.0 – 2.0d', count: 0, min: 1.0, max: 2.0 },
    { label: '2.0 – 3.0d', count: 0, min: 2.0, max: 3.0 },
    { label: '3.0 – 4.0d', count: 0, min: 3.0, max: 4.0 },
    { label: '≥ 4.0d', count: 0, min: 4.0, max: Infinity },
  ];

  dataPoints.forEach((dp) => {
    const err = dp.cycle_absolute_error;
    if (err < 1.0) bins[0].count++;
    else if (err < 2.0) bins[1].count++;
    else if (err < 3.0) bins[2].count++;
    else if (err < 4.0) bins[3].count++;
    else bins[4].count++;
  });

  const total = dataPoints.length;
  const maxBinCount = Math.max(...bins.map((b) => b.count), 1);

  return (
    <Card className="p-4 bg-white border-slate-200 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-4 w-4 text-indigo-600" />
          <h4 className="text-xs font-bold text-slate-900">
            Absolute Error Distribution (Cycle Length)
          </h4>
        </div>
        <span className="text-[11px] text-slate-400">Total: {total} evaluations</span>
      </div>

      <div className="space-y-2 pt-1">
        {bins.map((bin) => {
          const pct = Math.round((bin.count / total) * 100);
          const widthPct = Math.round((bin.count / maxBinCount) * 100);

          return (
            <div key={bin.label} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-slate-700 w-24 text-[11px]">{bin.label}</span>
                <span className="text-slate-500 text-[11px]">
                  {bin.count} {bin.count === 1 ? 'pred' : 'preds'} ({pct}%)
                </span>
              </div>
              <div className="h-2.5 w-full bg-slate-100 rounded-full overflow-hidden">
                <div
                  className="h-full bg-indigo-600 rounded-full transition-all duration-300"
                  style={{ width: `${widthPct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      <div className="flex items-start gap-1.5 text-[11px] text-slate-400 pt-1 border-t border-slate-100">
        <Info className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        <p>
          Binned distribution of absolute cycle-length prediction errors |actual - predicted|.
        </p>
      </div>
    </Card>
  );
};
