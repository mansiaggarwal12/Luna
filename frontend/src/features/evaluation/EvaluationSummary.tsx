import React from 'react';
import { BrainCircuit, CheckCircle2, Calendar, Target } from 'lucide-react';
import type { EvaluationSummaryResponse } from '../../types/evaluation';
import { Card } from '../../components/ui/Card';

interface EvaluationSummaryProps {
  summary: EvaluationSummaryResponse;
}

export const EvaluationSummary: React.FC<EvaluationSummaryProps> = ({ summary }) => {
  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
      <Card className="p-3.5 bg-white border-slate-200">
        <div className="flex items-center gap-2 text-slate-500 text-xs">
          <BrainCircuit className="h-3.5 w-3.5 text-indigo-600" />
          <span>Predictions Generated</span>
        </div>
        <div className="mt-1.5 text-2xl font-bold text-slate-900">
          {summary.total_predictions}
        </div>
        <span className="text-[10px] text-slate-400 block mt-0.5">Persisted forecasts</span>
      </Card>

      <Card className="p-3.5 bg-white border-slate-200">
        <div className="flex items-center gap-2 text-slate-500 text-xs">
          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
          <span>Predictions Evaluated</span>
        </div>
        <div className="mt-1.5 text-2xl font-bold text-slate-900">
          {summary.evaluated_predictions}
        </div>
        <span className="text-[10px] text-slate-400 block mt-0.5">With actual outcome feedback</span>
      </Card>

      <Card className="p-3.5 bg-white border-slate-200">
        <div className="flex items-center gap-2 text-slate-500 text-xs">
          <Calendar className="h-3.5 w-3.5 text-indigo-600" />
          <span>Cycle Outcomes</span>
        </div>
        <div className="mt-1.5 text-2xl font-bold text-slate-900">
          {summary.cycle_evaluated_count}
        </div>
        <span className="text-[10px] text-slate-400 block mt-0.5">Completed cycle lengths</span>
      </Card>

      <Card className="p-3.5 bg-white border-slate-200">
        <div className="flex items-center gap-2 text-slate-500 text-xs">
          <Target className="h-3.5 w-3.5 text-indigo-600" />
          <span>Ovulation Outcomes</span>
        </div>
        <div className="mt-1.5 text-2xl font-bold text-slate-900">
          {summary.ovulation_evaluated_count}
        </div>
        <span className="text-[10px] text-slate-400 block mt-0.5">Observed ovulation days</span>
      </Card>
    </div>
  );
};
