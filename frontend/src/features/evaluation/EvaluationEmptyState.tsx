import React from 'react';
import { BarChart2 } from 'lucide-react';
import { Card } from '../../components/ui/Card';

export const EvaluationEmptyState: React.FC = () => {
  return (
    <Card className="rounded-2xl border border-slate-200 bg-slate-50/50 p-8 text-center space-y-3">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400">
        <BarChart2 className="h-6 w-6" />
      </div>
      <div className="space-y-1">
        <h4 className="text-sm font-bold text-slate-800">
          No evaluated predictions yet
        </h4>
        <p className="text-xs text-slate-500 max-w-md mx-auto leading-relaxed">
          Evaluation summarizes stored predictions that have been paired with recorded actual outcomes.
          Once you complete a cycle and record the actual outcome on a prediction card, descriptive performance
          and interval coverage metrics will appear here.
        </p>
      </div>
    </Card>
  );
};
