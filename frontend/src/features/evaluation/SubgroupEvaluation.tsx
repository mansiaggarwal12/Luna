import React from 'react';
import { Layers, AlertTriangle, Info } from 'lucide-react';
import type { SubgroupMetricResponse } from '../../types/evaluation';
import { Card } from '../../components/ui/Card';

interface SubgroupEvaluationProps {
  subgroups: SubgroupMetricResponse[];
}

export const SubgroupEvaluation: React.FC<SubgroupEvaluationProps> = ({ subgroups }) => {
  if (!subgroups || subgroups.length === 0) {
    return null;
  }

  return (
    <Card className="p-4 bg-white border-slate-200 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-indigo-600" />
          <h4 className="text-xs font-bold text-slate-900">
            Subgroup Evaluation by Tracking History Maturity
          </h4>
        </div>
        <span className="text-[11px] text-slate-400">
          History strata
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="border-b border-slate-200 text-slate-500 font-semibold bg-slate-50/50">
              <th className="py-2 px-3">History Tier</th>
              <th className="py-2 px-3">Sample Size (n)</th>
              <th className="py-2 px-3">MAE (Cycle)</th>
              <th className="py-2 px-3">Empirical Coverage</th>
              <th className="py-2 px-3">Reliability Notice</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-slate-700">
            {subgroups.map((sg) => (
              <tr key={sg.subgroup_name} className="hover:bg-slate-50/60 transition-colors">
                <td className="py-2.5 px-3 font-semibold text-slate-900">
                  {sg.subgroup_name === 'cold_start' ? 'Cold Start (t=0)' : `Maturity ${sg.subgroup_name}`}
                </td>
                <td className="py-2.5 px-3">{sg.sample_size}</td>
                <td className="py-2.5 px-3">
                  {sg.mae !== null && sg.mae !== undefined ? `${sg.mae.toFixed(1)} days` : '—'}
                </td>
                <td className="py-2.5 px-3">
                  {sg.empirical_coverage !== null && sg.empirical_coverage !== undefined ? (
                    <span className="font-semibold text-slate-900">
                      {(sg.empirical_coverage * 100).toFixed(1)}%
                    </span>
                  ) : (
                    '—'
                  )}
                </td>
                <td className="py-2.5 px-3">
                  {sg.is_small_sample ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-medium bg-amber-50 text-amber-700 border border-amber-200">
                      <AlertTriangle className="h-3 w-3 shrink-0" />
                      Small sample (n &lt; 3) – estimates may be unstable
                    </span>
                  ) : (
                    <span className="text-[11px] text-slate-400">Stable</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex items-start gap-1.5 text-[11px] text-slate-400 pt-1">
        <Info className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        <p>
          Subgroups reflect cycle tracking maturity when the prediction was generated.
          Descriptive performance comparisons should not be interpreted as ranking models or establishing biological differences.
        </p>
      </div>
    </Card>
  );
};
