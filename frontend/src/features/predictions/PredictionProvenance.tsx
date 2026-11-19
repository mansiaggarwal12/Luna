import React, { useState } from 'react';
import { ChevronDown, ChevronRight, Cpu } from 'lucide-react';
import type { PredictionMetadataResponse } from '../../types/predictions';

interface PredictionProvenanceProps {
  metadata: PredictionMetadataResponse;
}

export const PredictionProvenance: React.FC<PredictionProvenanceProps> = ({ metadata }) => {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="rounded-xl border border-slate-200 bg-white overflow-hidden text-xs">
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-center justify-between p-3 text-left font-medium text-slate-700 hover:bg-slate-50 transition-colors"
      >
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-slate-500" />
          <span>Model Architecture & Audit Provenance</span>
        </div>
        {isOpen ? (
          <ChevronDown className="h-4 w-4 text-slate-400" />
        ) : (
          <ChevronRight className="h-4 w-4 text-slate-400" />
        )}
      </button>

      {isOpen && (
        <div className="border-t border-slate-100 bg-slate-50/50 p-3 space-y-2 text-slate-600">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <div>
              <span className="text-slate-400 block text-[11px]">Model Identifier</span>
              <span className="font-mono text-slate-800">{metadata.model_version}</span>
            </div>
            <div>
              <span className="text-slate-400 block text-[11px]">Calibration Version</span>
              <span className="font-mono text-slate-800">{metadata.calibration_version}</span>
            </div>
            <div>
              <span className="text-slate-400 block text-[11px]">Input Cycles Processed</span>
              <span className="font-semibold text-slate-800">
                {metadata.history_count} total ({metadata.edo_history_count} with ovulation)
              </span>
            </div>
            <div>
              <span className="text-slate-400 block text-[11px]">Execution Timestamp</span>
              <span className="font-mono text-slate-800">{metadata.prediction_timestamp}</span>
            </div>
          </div>
          {metadata.is_cold_start && (
            <p className="text-[11px] text-amber-700 bg-amber-50 rounded p-1.5 border border-amber-200">
              Generated in cold-start mode without user historical records.
            </p>
          )}
        </div>
      )}
    </div>
  );
};
