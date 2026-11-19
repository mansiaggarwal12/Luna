import React, { useState } from 'react';
import { Target } from 'lucide-react';
import type { PredictionResponse } from '../../types/predictions';
import type { PredictionFeedbackResponse } from '../../types/feedback';
import { CyclePrediction } from './CyclePrediction';
import { OvulationPrediction } from './OvulationPrediction';
import { JointPrediction } from './JointPrediction';
import { PredictionProvenance } from './PredictionProvenance';
import { PredictionDisclaimer } from './PredictionDisclaimer';
import { FeedbackForm } from '../feedback/FeedbackForm';
import { FeedbackResult } from '../feedback/FeedbackResult';
import { Button } from '../../components/ui/Button';

interface PredictionCardProps {
  prediction: PredictionResponse;
  title?: string;
}

export const PredictionCard: React.FC<PredictionCardProps> = ({
  prediction,
  title = 'Statistical Cycle Forecast',
}) => {
  const [isRecordingOutcome, setIsRecordingOutcome] = useState(false);
  const [recordedFeedback, setRecordedFeedback] = useState<PredictionFeedbackResponse | null>(null);

  const activeFeedback = recordedFeedback || prediction.feedback;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-bold text-slate-900 tracking-tight">
          {title}
        </h3>
        {prediction.id && (
          <span className="font-mono text-[11px] text-slate-400">
            ID: {prediction.id.slice(0, 8)}...
          </span>
        )}
      </div>

      {/* Grid of Marginal Estimates */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <CyclePrediction prediction={prediction.cycle_length} />
        <OvulationPrediction prediction={prediction.ovulation_day} />
      </div>

      {/* Joint Prediction Region */}
      <JointPrediction prediction={prediction.joint_prediction} />

      {/* Actual Outcome Tracking / Post-Prediction Feedback Loop */}
      {activeFeedback ? (
        <FeedbackResult
          feedback={activeFeedback}
          predictedCyclePoint={prediction.cycle_length.point}
          predictedCycleInterval={{
            lower: prediction.cycle_length.lower,
            upper: prediction.cycle_length.upper,
          }}
          predictedOvulationPoint={prediction.ovulation_day.point}
          predictedOvulationInterval={{
            lower: prediction.ovulation_day.lower,
            upper: prediction.ovulation_day.upper,
          }}
        />
      ) : isRecordingOutcome && prediction.id ? (
        <FeedbackForm
          predictionId={prediction.id}
          predictedCycleLength={prediction.cycle_length.point}
          predictedOvulationDay={prediction.ovulation_day.point}
          onSuccess={(result) => {
            setRecordedFeedback(result);
            setIsRecordingOutcome(false);
          }}
          onCancel={() => setIsRecordingOutcome(false)}
        />
      ) : prediction.id ? (
        <div className="rounded-xl border border-dashed border-indigo-200 bg-indigo-50/30 p-4 flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="space-y-0.5 text-center sm:text-left">
            <h4 className="text-xs font-bold text-slate-800">
              Completed this cycle?
            </h4>
            <p className="text-[11px] text-slate-500">
              Record the actual observed outcome to evaluate this prediction.
            </p>
          </div>
          <Button
            type="button"
            onClick={() => setIsRecordingOutcome(true)}
            className="text-xs py-1.5 px-3 bg-indigo-600 hover:bg-indigo-700 text-white font-medium shrink-0 flex items-center gap-1.5"
          >
            <Target className="h-3.5 w-3.5" />
            Record actual outcome
          </Button>
        </div>
      ) : null}

      {/* Provenance & Disclaimer */}
      <div className="space-y-3 pt-2">
        <PredictionProvenance metadata={prediction.metadata} />
        <PredictionDisclaimer customText={prediction.metadata.disclaimer} />
      </div>
    </div>
  );
};
