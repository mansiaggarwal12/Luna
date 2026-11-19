import React from 'react';
import { ShieldCheck, Info } from 'lucide-react';
import type { ConfidenceCoverageResponse } from '../../types/evaluation';
import { Card } from '../../components/ui/Card';

interface CoverageTableProps {
  coverages: ConfidenceCoverageResponse[];
}

export const CoverageTable: React.FC<CoverageTableProps> = ({ coverages }) => {
  if (!coverages || coverages.length === 0) {
    return null;
  }

  return (
    <Card className="p-4 bg-white border-slate-200 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-indigo-600" />
          <h4 className="text-xs font-bold text-slate-900">
            Empirical Prediction Interval Coverage
          </h4>
        </div>
        <span className="text-[11px] text-slate-400">
          Grouped by calibrated nominal level
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 font-semibold bg-slate-50/50">
              <th className="py-2 px-3">Nominal Confidence</th>
              <th className="py-2 px-3">Evaluated Count (n)</th>
              <th className="py-2 px-3">Empirical Coverage</th>
              <th className="py-2 px-3">Mean Interval Width</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-slate-700">
            {coverages.map((c) => (
              <tr key={c.confidence_level} className="hover:bg-slate-50/60 transition-colors">
                <td className="py-2.5 px-3 font-semibold text-slate-900">
                  {Math.round(c.confidence_level * 100)}%
                </td>
                <td className="py-2.5 px-3">{c.evaluated_count}</td>
                <td className="py-2.5 px-3">
                  <span
                    className={`inline-block px-2 py-0.5 rounded text-[11px] font-semibold border ${
                      c.empirical_coverage >= c.confidence_level
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : 'bg-amber-50 text-amber-700 border-amber-200'
                    }`}
                  >
                    {(c.empirical_coverage * 100).toFixed(1)}%
                  </span>
                </td>
                <td className="py-2.5 px-3 font-mono text-[11px]">
                  {c.mean_interval_width.toFixed(1)} days
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex items-start gap-1.5 text-[11px] text-slate-400 pt-1">
        <Info className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        <p>
          Empirical coverage reflects the fraction of stored actual outcomes falling inside the calibrated prediction interval.
          Confidence levels represent participant-grouped calibration targets and do not imply an individual clinical guarantee.
        </p>
      </div>
    </Card>
  );
};
