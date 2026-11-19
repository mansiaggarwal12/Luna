import React, { useState } from 'react';
import { ScatterChart, Info } from 'lucide-react';
import type { EvaluatedDataPoint } from '../../types/evaluation';
import { Card } from '../../components/ui/Card';

interface PredictionVsActualProps {
  dataPoints: EvaluatedDataPoint[];
}

export const PredictionVsActual: React.FC<PredictionVsActualProps> = ({ dataPoints }) => {
  const [metricType, setMetricType] = useState<'cycle' | 'ovulation'>('cycle');

  if (!dataPoints || dataPoints.length === 0) {
    return null;
  }

  const hasOvulationPoints = dataPoints.some((d) => d.actual_ovulation_day !== null && d.actual_ovulation_day !== undefined);

  // Filter points based on metricType
  const points = dataPoints
    .filter((d) => {
      if (metricType === 'cycle') return true;
      return d.actual_ovulation_day !== null && d.actual_ovulation_day !== undefined && d.predicted_ovulation_day !== null;
    })
    .map((d) => {
      if (metricType === 'cycle') {
        return {
          id: d.prediction_id,
          x: d.predicted_cycle_length,
          y: d.actual_cycle_length,
          inInterval: d.cycle_in_interval,
          err: d.cycle_error,
        };
      }
      return {
        id: d.prediction_id,
        x: d.predicted_ovulation_day!,
        y: d.actual_ovulation_day!,
        inInterval: d.ovulation_in_interval ?? false,
        err: d.ovulation_error ?? 0,
      };
    });

  if (points.length === 0) {
    return null;
  }

  // Determine dynamic plot bounds with padding
  const minVal = Math.min(...points.map((p) => Math.min(p.x, p.y)));
  const maxVal = Math.max(...points.map((p) => Math.max(p.x, p.y)));
  const plotMin = Math.max(0, Math.floor(minVal - 2));
  const plotMax = Math.ceil(maxVal + 2);
  const range = plotMax - plotMin || 1;

  // SVG dimensions
  const width = 380;
  const height = 260;
  const padding = 45;
  const plotW = width - padding * 2;
  const plotH = height - padding * 2;

  // Scale functions
  const scaleX = (val: number) => padding + ((val - plotMin) / range) * plotW;
  const scaleY = (val: number) => height - padding - ((val - plotMin) / range) * plotH;

  return (
    <Card className="p-4 bg-white border-slate-200 space-y-3">
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
        <div className="flex items-center gap-2">
          <ScatterChart className="h-4 w-4 text-indigo-600" />
          <h4 className="text-xs font-bold text-slate-900">
            Actual vs. Predicted Outcomes
          </h4>
        </div>

        {hasOvulationPoints && (
          <div className="flex items-center gap-1 bg-slate-100 p-0.5 rounded-lg text-[11px] font-medium">
            <button
              type="button"
              onClick={() => setMetricType('cycle')}
              className={`px-2 py-0.5 rounded-md transition-colors ${
                metricType === 'cycle' ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              Cycle Length
            </button>
            <button
              type="button"
              onClick={() => setMetricType('ovulation')}
              className={`px-2 py-0.5 rounded-md transition-colors ${
                metricType === 'ovulation' ? 'bg-white text-indigo-700 shadow-xs' : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              Ovulation Day
            </button>
          </div>
        )}
      </div>

      <div className="flex flex-col items-center">
        {/* SVG Scatter Plot */}
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full max-w-sm sm:max-w-md h-auto select-none"
          role="img"
          aria-label={`Scatter plot of predicted vs actual ${metricType} values`}
        >
          {/* Grid lines */}
          <line
            x1={padding}
            y1={height - padding}
            x2={width - padding}
            y2={height - padding}
            stroke="#cbd5e1"
            strokeWidth="1.5"
          />
          <line
            x1={padding}
            y1={padding}
            x2={padding}
            y2={height - padding}
            stroke="#cbd5e1"
            strokeWidth="1.5"
          />

          {/* Identity diagonal (y = x) */}
          <line
            x1={scaleX(plotMin)}
            y1={scaleY(plotMin)}
            x2={scaleX(plotMax)}
            y2={scaleY(plotMax)}
            stroke="#94a3b8"
            strokeDasharray="4 4"
            strokeWidth="1.5"
          />

          {/* Scatter points */}
          {points.map((pt, idx) => (
            <g key={pt.id + idx}>
              <circle
                cx={scaleX(pt.x)}
                cy={scaleY(pt.y)}
                r="5"
                fill={pt.inInterval ? '#10b981' : '#f59e0b'}
                stroke="#ffffff"
                strokeWidth="1.5"
                className="transition-transform hover:scale-125"
              >
                <title>
                  Predicted: {pt.x}d | Actual: {pt.y}d | Error: {pt.err > 0 ? `+${pt.err}` : pt.err}d (
                  {pt.inInterval ? 'Inside interval' : 'Outside interval'})
                </title>
              </circle>
            </g>
          ))}

          {/* Axis labels */}
          <text
            x={width / 2}
            y={height - 10}
            textAnchor="middle"
            className="text-[10px] fill-slate-500 font-medium"
          >
            Predicted {metricType === 'cycle' ? 'Cycle Length (days)' : 'Ovulation (day)'}
          </text>
          <text
            x={15}
            y={height / 2}
            textAnchor="middle"
            transform={`rotate(-90 15 ${height / 2})`}
            className="text-[10px] fill-slate-500 font-medium"
          >
            Actual Observed {metricType === 'cycle' ? '(days)' : '(day)'}
          </text>

          {/* Ticks */}
          <text x={scaleX(plotMin)} y={height - padding + 15} textAnchor="middle" className="text-[9px] fill-slate-400">
            {plotMin}
          </text>
          <text x={scaleX(plotMax)} y={height - padding + 15} textAnchor="middle" className="text-[9px] fill-slate-400">
            {plotMax}
          </text>
          <text x={padding - 8} y={scaleY(plotMin) + 3} textAnchor="end" className="text-[9px] fill-slate-400">
            {plotMin}
          </text>
          <text x={padding - 8} y={scaleY(plotMax) + 3} textAnchor="end" className="text-[9px] fill-slate-400">
            {plotMax}
          </text>
        </svg>

        {/* Legend */}
        <div className="flex items-center gap-4 text-[11px] text-slate-500 pt-2">
          <div className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
            <span>Inside interval ({points.filter((p) => p.inInterval).length})</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-amber-500" />
            <span>Outside interval ({points.filter((p) => !p.inInterval).length})</span>
          </div>
          <div className="flex items-center gap-1.5 text-slate-400">
            <span className="w-4 border-t border-dashed border-slate-400" />
            <span>Identity line (y = x)</span>
          </div>
        </div>
      </div>

      <div className="flex items-start gap-1.5 text-[11px] text-slate-400 pt-1">
        <Info className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        <p>
          Points closer to the diagonal dashed line indicate closer alignment between predicted and actual outcomes.
        </p>
      </div>
    </Card>
  );
};
