import React from 'react';
import { AlertCircle } from 'lucide-react';

interface PredictionDisclaimerProps {
  customText?: string;
}

export const PredictionDisclaimer: React.FC<PredictionDisclaimerProps> = ({ customText }) => {
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3.5 text-xs text-slate-600 leading-relaxed">
      <div className="flex items-start gap-2">
        <AlertCircle className="h-4 w-4 text-slate-500 mt-0.5 shrink-0" />
        <div>
          <p className="font-semibold text-slate-800">Statistical Research Notice</p>
          <p className="mt-0.5">
            {customText ||
              "LUNA provides statistical estimates based on recorded cycle history. Prediction intervals reflect validation under the project's participant-grouped evaluation framework and are not individual or clinical guarantees. LUNA is not a diagnostic tool, fertile window calculator, or contraception device."}
          </p>
        </div>
      </div>
    </div>
  );
};
