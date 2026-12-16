import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { extractApiError } from '../services/api';
import { workOrderService } from '../services/nexusApi';
import type { MaintenanceRecord } from '../types';
import { formatDateTime } from '../utils/formatters';

export const MaintenanceHistoryPage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [records, setRecords] = useState<MaintenanceRecord[]>([]);

  const load = async () => {
    setError(null);
    try {
      setRecords(await workOrderService.listMaintenanceHistory());
    } catch (err) {
      setError(extractApiError(err, 'Failed to load maintenance history.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState message="Loading maintenance records..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (records.length === 0) {
    return (
      <EmptyState
        title="No maintenance history recorded yet"
        description="Completed work orders automatically log structured maintenance records here."
      />
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
            <tr>
              <th className="px-4 py-3">Asset</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Summary</th>
              <th className="px-4 py-3">Parts Replaced</th>
              <th className="px-4 py-3">Technician</th>
              <th className="px-4 py-3">Downtime</th>
              <th className="px-4 py-3">Performed At</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {records.map((r) => (
              <tr key={r.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-semibold">
                  <Link to={`/assets/${r.asset_id}`} className="text-[#2563EB] hover:underline">
                    {r.asset_code || `Asset #${r.asset_id}`}
                  </Link>
                  <div className="text-[11px] font-normal text-slate-500">{r.asset_name}</div>
                </td>
                <td className="px-4 py-3 text-slate-700">{r.maintenance_type}</td>
                <td className="px-4 py-3 max-w-md text-slate-700">{r.summary}</td>
                <td className="px-4 py-3 text-slate-600">{r.parts_replaced || '—'}</td>
                <td className="px-4 py-3 text-slate-700">{r.performed_by_name || '—'}</td>
                <td className="px-4 py-3 tabular-nums text-slate-700">{r.downtime_hours} hrs</td>
                <td className="px-4 py-3 text-slate-500">{formatDateTime(r.performed_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
