import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Play, Wrench, X } from 'lucide-react';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { SeverityBadge, StatusPill } from '../components/ui/StatusBadge';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import { sensorService, workOrderService } from '../services/nexusApi';
import type { AssetSensorSummary, WorkOrder } from '../types';
import { formatDateTime, formatSensorLabel } from '../utils/formatters';

export const TechnicianPortalPage: React.FC = () => {
  const { showToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([]);
  const [sensorSnapshots, setSensorSnapshots] = useState<Record<number, AssetSensorSummary>>({});

  // Completion modal
  const [completingWo, setCompletingWo] = useState<WorkOrder | null>(null);
  const [report, setReport] = useState('');
  const [parts, setParts] = useState('');
  const [downtime, setDowntime] = useState('1.5');
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const loadAssigned = async () => {
    setError(null);
    try {
      const wos = await workOrderService.list({ assigned_to_me: true });
      setWorkOrders(wos);
      const uniqueAssetIds = Array.from(new Set(wos.map((w) => w.asset_id)));
      const summaries = await Promise.all(
        uniqueAssetIds.map(async (aid) => {
          try {
            return [aid, await sensorService.getSummary(aid)] as const;
          } catch {
            return null;
          }
        })
      );
      const map: Record<number, AssetSensorSummary> = {};
      for (const item of summaries) {
        if (item) map[item[0]] = item[1];
      }
      setSensorSnapshots(map);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load assigned work orders.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAssigned();
  }, []);

  const handleStartWork = async (wo: WorkOrder) => {
    try {
      await workOrderService.update(wo.id, { status: 'In Progress', version: wo.version });
      showToast(`${wo.work_order_number} marked In Progress.`, 'success');
      await loadAssigned();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to start work order.'), 'error');
    }
  };

  const handleComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!completingWo || report.trim().length < 10) {
      showToast('Completion report must be at least 10 characters.', 'error');
      return;
    }
    setSubmitting(true);
    try {
      await workOrderService.complete(completingWo.id, {
        completion_report: report.trim(),
        parts_replaced: parts.trim() || undefined,
        downtime_hours: Number(downtime) || 0,
        maintenance_notes: notes.trim() || undefined,
        resolve_related_alert: true,
        version: completingWo.version,
      });
      showToast(`${completingWo.work_order_number} completed & maintenance recorded.`, 'success');
      setCompletingWo(null);
      setReport('');
      setParts('');
      setNotes('');
      await loadAssigned();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to complete work order.'), 'error');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState message="Loading your assigned tasks..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadAssigned} />;

  const activeWos = workOrders.filter((w) => w.status !== 'Completed');
  const completedWos = workOrders.filter((w) => w.status === 'Completed');

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900">
            Assigned Maintenance Queue ({activeWos.length} active)
          </h2>
          <p className="text-xs text-slate-500">
            Inspect asset sensor conditions, execute corrective actions, and submit completion reports.
          </p>
        </div>
      </div>

      {activeWos.length === 0 ? (
        <EmptyState
          title="No active work orders assigned"
          description="When a maintenance manager assigns a task to you, it will appear here with live asset diagnostics."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {activeWos.map((wo) => {
            const snap = sensorSnapshots[wo.asset_id];
            return (
              <div key={wo.id} className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col justify-between">
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-slate-500">{wo.work_order_number}</span>
                        <SeverityBadge severity={wo.priority} />
                        <StatusPill value={wo.status} />
                      </div>
                      <h3 className="mt-1.5 text-sm font-semibold text-slate-900">{wo.title}</h3>
                      <Link
                        to={`/assets/${wo.asset_id}`}
                        className="text-xs font-medium text-[#2563EB] hover:underline"
                      >
                        {wo.asset_code} — {wo.asset_name} ({wo.asset_type})
                      </Link>
                    </div>
                  </div>

                  <p className="mt-3 rounded-lg bg-slate-50 border border-slate-100 p-3 text-xs text-slate-700 leading-relaxed">
                    {wo.description}
                  </p>

                  {wo.maintenance_notes && (
                    <p className="mt-2 text-xs text-slate-500">
                      <span className="font-semibold text-slate-700">Instructions:</span> {wo.maintenance_notes}
                    </p>
                  )}

                  {snap && (
                    <div className="mt-4">
                      <div className="flex items-center justify-between text-[11px] font-semibold text-slate-500 uppercase mb-2">
                        <span>Live Sensor Condition</span>
                        <span>Last: {formatDateTime(snap.last_sensor_at)}</span>
                      </div>
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                        {['temperature', 'vibration', 'pressure', 'power_consumption'].map((st) => {
                          const r = snap.latest_readings[st];
                          return (
                            <div
                              key={st}
                              className={`rounded-lg border px-2.5 py-2 ${
                                r?.is_anomaly ? 'border-red-200 bg-red-50' : 'border-slate-200 bg-slate-50'
                              }`}
                            >
                              <div className="text-[10px] text-slate-500">{formatSensorLabel(st)}</div>
                              <div className="font-bold tabular-nums text-slate-900">
                                {r ? `${r.value} ${r.unit}` : '—'}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>

                <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <span className="text-[11px] text-slate-400">
                    Due: {formatDateTime(wo.due_date)}
                  </span>
                  <div className="flex items-center gap-2">
                    {wo.status !== 'In Progress' && (
                      <button
                        onClick={() => handleStartWork(wo)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Play className="h-3.5 w-3.5" />
                        Start Work
                      </button>
                    )}
                    <button
                      onClick={() => setCompletingWo(wo)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-[#16A34A] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Submit Completion Report
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {completedWos.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="border-b border-slate-100 px-5 py-3.5 flex items-center gap-2">
            <Wrench className="h-4 w-4 text-slate-500" />
            <h3 className="text-sm font-semibold text-slate-900">Recently Completed by You</h3>
          </div>
          <div className="divide-y divide-slate-100 text-xs">
            {completedWos.slice(0, 5).map((wo) => (
              <div key={wo.id} className="px-5 py-3 flex items-center justify-between gap-4">
                <div>
                  <span className="font-semibold text-slate-900">{wo.work_order_number}</span> · {wo.asset_code} — {wo.completion_report}
                </div>
                <span className="text-slate-400 shrink-0">{formatDateTime(wo.completed_at)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Completion Report Modal */}
      {completingWo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-semibold text-slate-900">
                Complete {completingWo.work_order_number}
              </h3>
              <button onClick={() => setCompletingWo(null)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleComplete} className="mt-4 space-y-4 text-xs">
              <div>
                <label className="font-semibold text-slate-700">Completion Report *</label>
                <textarea
                  value={report}
                  onChange={(e) => setReport(e.target.value)}
                  rows={3}
                  placeholder="Describe root cause found, repairs performed, and post-repair test results..."
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700">Parts Replaced</label>
                  <input
                    value={parts}
                    onChange={(e) => setParts(e.target.value)}
                    placeholder="e.g. SKF Bearing Set"
                    className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                  />
                </div>
                <div>
                  <label className="font-semibold text-slate-700">Downtime Hours</label>
                  <input
                    type="number"
                    step="0.5"
                    min="0"
                    value={downtime}
                    onChange={(e) => setDowntime(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                  />
                </div>
              </div>
              <div>
                <label className="font-semibold text-slate-700">Additional Notes</label>
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                />
              </div>
              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setCompletingWo(null)}
                  className="rounded-lg border border-slate-200 px-4 py-2 font-medium text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="rounded-lg bg-[#16A34A] px-4 py-2 font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  {submitting ? 'Submitting...' : 'Submit & Complete'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
