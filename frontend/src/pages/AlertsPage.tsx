import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, CheckCheck } from 'lucide-react';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { SeverityBadge, StatusPill } from '../components/ui/StatusBadge';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import { alertService } from '../services/nexusApi';
import type { Alert } from '../types';
import { formatDateTime } from '../utils/formatters';

export const AlertsPage: React.FC = () => {
  const { showToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');

  const loadAlerts = async () => {
    setError(null);
    try {
      const rows = await alertService.list({
        status: statusFilter || undefined,
        severity: severityFilter || undefined,
      });
      setAlerts(rows);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load alerts.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAlerts();
  }, [statusFilter, severityFilter]);

  const handleAck = async (id: number) => {
    try {
      await alertService.acknowledge(id);
      showToast('Alert acknowledged.', 'success');
      await loadAlerts();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to acknowledge alert.'), 'error');
    }
  };

  const handleResolve = async (id: number) => {
    try {
      await alertService.resolve(id);
      showToast('Alert resolved.', 'success');
      await loadAlerts();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to resolve alert.'), 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium"
        >
          <option value="">All Statuses</option>
          <option value="Open">Open</option>
          <option value="Acknowledged">Acknowledged</option>
          <option value="Resolved">Resolved</option>
        </select>

        <select
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium"
        >
          <option value="">All Severities</option>
          <option value="Critical">Critical</option>
          <option value="High">High</option>
          <option value="Medium">Medium</option>
          <option value="Low">Low</option>
        </select>
      </div>

      {loading && <LoadingState message="Loading alerts..." />}
      {error && <ErrorBanner message={error} onRetry={loadAlerts} />}

      {!loading && !error && alerts.length === 0 && (
        <EmptyState
          title="No alerts match the current filters"
          description="Deduplicated alerts appear here when thresholds, failure risks, or stale sensors trigger."
        />
      )}

      {!loading && !error && alerts.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Severity</th>
                  <th className="px-4 py-3">Asset</th>
                  <th className="px-4 py-3">Alert Description</th>
                  <th className="px-4 py-3">Occurrences</th>
                  <th className="px-4 py-3">Last Triggered</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {alerts.map((al) => (
                  <tr key={al.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <SeverityBadge severity={al.severity} />
                    </td>
                    <td className="px-4 py-3 font-semibold">
                      <Link to={`/assets/${al.asset_id}`} className="text-[#2563EB] hover:underline">
                        {al.asset_code || `Asset #${al.asset_id}`}
                      </Link>
                      <div className="text-[11px] font-normal text-slate-500">{al.asset_name}</div>
                    </td>
                    <td className="px-4 py-3 max-w-md">
                      <div className="font-semibold text-slate-900">{al.title}</div>
                      <div className="text-slate-600 mt-0.5">{al.description}</div>
                    </td>
                    <td className="px-4 py-3 tabular-nums">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                        {al.occurrence_count}x
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-500">{formatDateTime(al.last_triggered_at)}</td>
                    <td className="px-4 py-3">
                      <StatusPill value={al.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        {al.status === 'Open' && (
                          <button
                            onClick={() => handleAck(al.id)}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                          >
                            <Check className="h-3 w-3" />
                            Acknowledge
                          </button>
                        )}
                        {al.status !== 'Resolved' && (
                          <button
                            onClick={() => handleResolve(al.id)}
                            className="inline-flex items-center gap-1 rounded-md bg-[#16A34A] px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-700"
                          >
                            <CheckCheck className="h-3 w-3" />
                            Resolve
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
