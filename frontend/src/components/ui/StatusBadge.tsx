import React from 'react';
import { getHealthCategory } from '../../utils/formatters';

export const HealthBadge: React.FC<{ score?: number | null; status?: string }> = ({ score, status }) => {
  if (status === 'insufficient_data' || score === null || score === undefined) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 border border-slate-200">
        <span className="h-1.5 w-1.5 rounded-full bg-slate-400" />
        Insufficient Data
      </span>
    );
  }
  const cat = getHealthCategory(score);
  const styles =
    cat === 'Good'
      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
      : cat === 'Watch'
      ? 'bg-amber-50 text-amber-700 border-amber-200'
      : 'bg-red-50 text-red-700 border-red-200';
  const dot =
    cat === 'Good' ? 'bg-emerald-600' : cat === 'Watch' ? 'bg-amber-600' : 'bg-red-600';

  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium tabular-nums ${styles}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {score.toFixed(0)}/100 · {cat}
    </span>
  );
};

export const SeverityBadge: React.FC<{ severity: string }> = ({ severity }) => {
  const map: Record<string, string> = {
    Critical: 'bg-red-50 text-red-700 border-red-200',
    High: 'bg-orange-50 text-orange-700 border-orange-200',
    Medium: 'bg-amber-50 text-amber-700 border-amber-200',
    Low: 'bg-blue-50 text-blue-700 border-blue-200',
  };
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${map[severity] || 'bg-slate-100 text-slate-700 border-slate-200'}`}>
      {severity}
    </span>
  );
};

export const StatusPill: React.FC<{ value: string }> = ({ value }) => {
  const map: Record<string, string> = {
    Operational: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Degraded: 'bg-amber-50 text-amber-700 border-amber-200',
    Critical: 'bg-red-50 text-red-700 border-red-200',
    Maintenance: 'bg-blue-50 text-blue-700 border-blue-200',
    Offline: 'bg-slate-100 text-slate-600 border-slate-200',
    Open: 'bg-red-50 text-red-700 border-red-200',
    Acknowledged: 'bg-amber-50 text-amber-700 border-amber-200',
    Assigned: 'bg-blue-50 text-blue-700 border-blue-200',
    'In Progress': 'bg-indigo-50 text-indigo-700 border-indigo-200',
    Resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    Completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  };
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${map[value] || 'bg-slate-100 text-slate-700 border-slate-200'}`}>
      {value}
    </span>
  );
};
