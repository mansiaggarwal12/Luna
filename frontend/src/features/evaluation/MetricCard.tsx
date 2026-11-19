import React from 'react';
import { Card } from '../../components/ui/Card';

interface MetricCardProps {
  title: string;
  value: string | number | null | undefined;
  unit?: string;
  description?: string;
  badge?: string;
}

export const MetricCard: React.FC<MetricCardProps> = ({
  title,
  value,
  unit,
  description,
  badge,
}) => {
  const displayValue = value !== null && value !== undefined ? `${value}${unit ? ` ${unit}` : ''}` : '—';

  return (
    <Card className="p-4 bg-white border-slate-200 flex flex-col justify-between">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-slate-600 block">{title}</span>
        {badge && (
          <span className="text-[10px] font-medium px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 border border-slate-200">
            {badge}
          </span>
        )}
      </div>
      <div className="mt-2">
        <span className="text-xl font-bold tracking-tight text-slate-900">{displayValue}</span>
      </div>
      {description && (
        <p className="mt-1 text-[11px] text-slate-400 leading-normal">{description}</p>
      )}
    </Card>
  );
};
