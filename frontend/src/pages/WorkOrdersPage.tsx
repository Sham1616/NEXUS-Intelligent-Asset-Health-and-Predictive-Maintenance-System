import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, UserPlus, X } from 'lucide-react';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { SeverityBadge, StatusPill } from '../components/ui/StatusBadge';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import { assetService, userService, workOrderService } from '../services/nexusApi';
import type { Asset, User, WorkOrder } from '../types';
import { formatDateTime } from '../utils/formatters';

export const WorkOrdersPage: React.FC = () => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([]);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [technicians, setTechnicians] = useState<User[]>([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');

  const [createOpen, setCreateOpen] = useState(false);
  const [newAssetId, setNewAssetId] = useState<number>(0);
  const [newTitle, setNewTitle] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [newPriority, setNewPriority] = useState('High');
  const [newTechId, setNewTechId] = useState<string>('');
  const [creating, setCreating] = useState(false);

  const [assignTarget, setAssignTarget] = useState<WorkOrder | null>(null);
  const [assignTechId, setAssignTechId] = useState<string>('');
  const [assignNotes, setAssignNotes] = useState('');

  const isManagerOrAdmin = user?.role === 'admin' || user?.role === 'maintenance_manager';

  const loadData = async () => {
    setError(null);
    try {
      const wos = await workOrderService.list({
        status: statusFilter || undefined,
        priority: priorityFilter || undefined,
      });
      setWorkOrders(wos);
      if (isManagerOrAdmin) {
        const [assetRes, techRes] = await Promise.all([
          assetService.list({ page_size: 100 }),
          userService.list('technician'),
        ]);
        setAssets(assetRes.items);
        setTechnicians(techRes);
        if (assetRes.items.length > 0 && newAssetId === 0) {
          setNewAssetId(assetRes.items[0].id);
        }
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load work orders.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [statusFilter, priorityFilter]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newAssetId || newTitle.trim().length < 3 || newDesc.trim().length < 5) {
      showToast('Provide asset, title, and description.', 'error');
      return;
    }
    setCreating(true);
    try {
      await workOrderService.create({
        asset_id: newAssetId,
        title: newTitle.trim(),
        description: newDesc.trim(),
        priority: newPriority,
        assigned_technician_id: newTechId ? Number(newTechId) : null,
      });
      showToast('Work order created.', 'success');
      setCreateOpen(false);
      setNewTitle('');
      setNewDesc('');
      await loadData();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to create work order.'), 'error');
    } finally {
      setCreating(false);
    }
  };

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignTarget || !assignTechId) return;
    try {
      await workOrderService.assign(assignTarget.id, {
        technician_id: Number(assignTechId),
        notes: assignNotes || undefined,
      });
      showToast(`Assigned ${assignTarget.work_order_number}.`, 'success');
      setAssignTarget(null);
      setAssignNotes('');
      await loadData();
    } catch (err) {
      showToast(extractApiError(err, 'Assignment failed.'), 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium"
          >
            <option value="">All Statuses</option>
            <option value="Open">Open</option>
            <option value="Assigned">Assigned</option>
            <option value="In Progress">In Progress</option>
            <option value="Completed">Completed</option>
          </select>

          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium"
          >
            <option value="">All Priorities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
        </div>

        {isManagerOrAdmin && (
          <button
            onClick={() => setCreateOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#2563EB] px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" />
            Create Work Order
          </button>
        )}
      </div>

      {loading && <LoadingState message="Loading work orders..." />}
      {error && <ErrorBanner message={error} onRetry={loadData} />}

      {!loading && !error && workOrders.length === 0 && (
        <EmptyState
          title="No work orders found"
          description="Critical alerts automatically generate work orders, or managers can create them manually."
        />
      )}

      {!loading && !error && workOrders.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Work Order</th>
                  <th className="px-4 py-3">Asset</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Assigned Technician</th>
                  <th className="px-4 py-3">Due Date</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {workOrders.map((wo) => (
                  <tr key={wo.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 max-w-sm">
                      <div className="font-semibold text-slate-900">{wo.work_order_number}</div>
                      <div className="text-slate-700 mt-0.5">{wo.title}</div>
                      {wo.completion_report && (
                        <div className="mt-1 text-[11px] text-emerald-700">
                          Report: {wo.completion_report}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 font-medium">
                      <Link to={`/assets/${wo.asset_id}`} className="text-[#2563EB] hover:underline">
                        {wo.asset_code}
                      </Link>
                      <div className="text-[11px] text-slate-500">{wo.asset_name}</div>
                    </td>
                    <td className="px-4 py-3">
                      <SeverityBadge severity={wo.priority} />
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {wo.assigned_technician_name || (
                        <span className="text-slate-400 italic">Unassigned</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-slate-500">{formatDateTime(wo.due_date)}</td>
                    <td className="px-4 py-3">
                      <StatusPill value={wo.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      {isManagerOrAdmin && wo.status !== 'Completed' && (
                        <button
                          onClick={() => {
                            setAssignTarget(wo);
                            setAssignTechId(
                              wo.assigned_technician_id
                                ? String(wo.assigned_technician_id)
                                : technicians[0]
                                ? String(technicians[0].id)
                                : ''
                            );
                          }}
                          className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          <UserPlus className="h-3 w-3" />
                          Assign
                        </button>
                      )}
                      {user?.role === 'technician' && wo.status !== 'Completed' && (
                        <Link
                          to="/technician"
                          className="rounded-md bg-[#2563EB] px-2.5 py-1 text-xs font-medium text-white"
                        >
                          Open in Portal
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Create Work Order Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-semibold text-slate-900">Create Work Order</h3>
              <button onClick={() => setCreateOpen(false)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="mt-4 space-y-4 text-xs">
              <div>
                <label className="font-semibold text-slate-700">Target Asset</label>
                <select
                  value={newAssetId}
                  onChange={(e) => setNewAssetId(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                >
                  {assets.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.asset_code} — {a.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-700">Title</label>
                <input
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="Inspect bearing assembly"
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700">Description & Instructions</label>
                <textarea
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  rows={3}
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-semibold text-slate-700">Priority</label>
                  <select
                    value={newPriority}
                    onChange={(e) => setNewPriority(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                  >
                    <option value="Low">Low</option>
                    <option value="Medium">Medium</option>
                    <option value="High">High</option>
                    <option value="Critical">Critical</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-slate-700">Assign Technician</label>
                  <select
                    value={newTechId}
                    onChange={(e) => setNewTechId(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                  >
                    <option value="">Unassigned</option>
                    {technicians.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.full_name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setCreateOpen(false)}
                  className="rounded-lg border border-slate-200 px-4 py-2 font-medium text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="rounded-lg bg-[#2563EB] px-4 py-2 font-semibold text-white"
                >
                  {creating ? 'Creating...' : 'Create'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Assign Technician Modal */}
      {assignTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-semibold text-slate-900">
                Assign {assignTarget.work_order_number}
              </h3>
              <button onClick={() => setAssignTarget(null)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleAssign} className="mt-4 space-y-4 text-xs">
              <div>
                <label className="font-semibold text-slate-700">Technician</label>
                <select
                  value={assignTechId}
                  onChange={(e) => setAssignTechId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                >
                  {technicians.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.full_name} ({t.department || 'Maintenance'})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="font-semibold text-slate-700">Dispatch Notes</label>
                <textarea
                  value={assignNotes}
                  onChange={(e) => setAssignNotes(e.target.value)}
                  rows={2}
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2"
                />
              </div>
              <div className="flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setAssignTarget(null)}
                  className="rounded-lg border border-slate-200 px-4 py-2 font-medium text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#2563EB] px-4 py-2 font-semibold text-white"
                >
                  Assign Technician
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
