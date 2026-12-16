import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Eye, Pencil, Plus, Search, Trash2, X } from 'lucide-react';
import { ConfirmDialog } from '../components/ui/ConfirmDialog';
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { HealthBadge, StatusPill } from '../components/ui/StatusBadge';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import { assetService } from '../services/nexusApi';
import type { Asset } from '../types';

const assetSchema = z.object({
  asset_code: z.string().min(2).max(64).regex(/^[A-Za-z0-9_-]+$/, 'Alphanumeric, _ or - only'),
  name: z.string().min(2, 'Name is required'),
  asset_type: z.enum(['Pump', 'Chiller', 'Generator', 'AHU', 'Elevator']),
  description: z.string().optional(),
  location: z.string().min(2, 'Location is required'),
  building: z.string().min(1, 'Building is required'),
  manufacturer: z.string().min(2, 'Manufacturer is required'),
  model_number: z.string().min(1, 'Model number is required'),
  serial_number: z.string().min(2, 'Serial number is required'),
  installation_date: z.string().min(1, 'Installation date is required'),
  simulation_profile: z.enum(['healthy', 'degrading', 'critical']),
});

type AssetFormValues = z.infer<typeof assetSchema>;

export const AssetsPage: React.FC = () => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [searchParams] = useSearchParams();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [assetType, setAssetType] = useState('');
  const [healthStatus, setHealthStatus] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editingAsset, setEditingAsset] = useState<Asset | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Asset | null>(null);
  const [deleting, setDeleting] = useState(false);

  const isAdmin = user?.role === 'admin';

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<AssetFormValues>({
    resolver: zodResolver(assetSchema),
    defaultValues: {
      asset_type: 'Pump',
      simulation_profile: 'healthy',
      installation_date: new Date().toISOString().slice(0, 10),
    },
  });

  const loadAssets = async () => {
    setError(null);
    try {
      const res = await assetService.list({
        search: search || undefined,
        asset_type: assetType || undefined,
        health_status: healthStatus || undefined,
        page_size: 100,
      });
      setAssets(res.items);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load assets.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAssets();
  }, [assetType, healthStatus]);

  const openCreateModal = () => {
    setEditingAsset(null);
    reset({
      asset_code: '',
      name: '',
      asset_type: 'Pump',
      description: '',
      location: '',
      building: '',
      manufacturer: '',
      model_number: '',
      serial_number: '',
      installation_date: new Date().toISOString().slice(0, 10),
      simulation_profile: 'healthy',
    });
    setModalOpen(true);
  };

  const openEditModal = (a: Asset) => {
    setEditingAsset(a);
    reset({
      asset_code: a.asset_code,
      name: a.name,
      asset_type: a.asset_type,
      description: a.description || '',
      location: a.location,
      building: a.building,
      manufacturer: a.manufacturer,
      model_number: a.model_number,
      serial_number: a.serial_number,
      installation_date: a.installation_date,
      simulation_profile: a.simulation_profile,
    });
    setModalOpen(true);
  };

  const onSubmit = async (values: AssetFormValues) => {
    try {
      if (editingAsset) {
        const { asset_code: _ignore, ...updatePayload } = values;
        await assetService.update(editingAsset.id, updatePayload);
        showToast(`Asset ${editingAsset.asset_code} updated.`, 'success');
      } else {
        await assetService.create(values);
        showToast(`Asset ${values.asset_code.toUpperCase()} registered.`, 'success');
      }
      setModalOpen(false);
      await loadAssets();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to save asset.'), 'error');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await assetService.remove(deleteTarget.id);
      showToast(`Asset ${deleteTarget.asset_code} deleted.`, 'success');
      setDeleteTarget(null);
      await loadAssets();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to delete asset.'), 'error');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap items-center gap-3 flex-1">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadAssets();
            }}
            className="relative flex-1 min-w-[220px] max-w-sm"
          >
            <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search code, name, location..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 pl-9 pr-3 py-2 text-xs focus:border-[#2563EB] focus:bg-white focus:outline-none"
            />
          </form>

          <select
            value={assetType}
            onChange={(e) => setAssetType(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700"
          >
            <option value="">All Asset Types</option>
            <option value="Pump">Pump</option>
            <option value="Chiller">Chiller</option>
            <option value="Generator">Generator</option>
            <option value="AHU">AHU</option>
            <option value="Elevator">Elevator</option>
          </select>

          <select
            value={healthStatus}
            onChange={(e) => setHealthStatus(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700"
          >
            <option value="">All Health Statuses</option>
            <option value="good">Good (80–100)</option>
            <option value="watch">Watch (50–79)</option>
            <option value="critical">Critical (&lt;50)</option>
            <option value="insufficient_data">Insufficient Data</option>
          </select>

          <button
            type="button"
            onClick={loadAssets}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Apply
          </button>
        </div>

        {isAdmin && (
          <button
            onClick={openCreateModal}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#2563EB] px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
          >
            <Plus className="h-4 w-4" />
            Add Asset
          </button>
        )}
      </div>

      {loading && <LoadingState message="Loading asset registry..." />}
      {error && <ErrorBanner message={error} onRetry={loadAssets} />}

      {!loading && !error && assets.length === 0 && (
        <EmptyState
          title="No matching assets found"
          description="Try clearing search filters or register a new industrial asset."
          action={
            isAdmin ? (
              <button
                onClick={openCreateModal}
                className="rounded-lg bg-[#2563EB] px-4 py-2 text-xs font-semibold text-white"
              >
                Register Asset
              </button>
            ) : undefined
          }
        />
      )}

      {!loading && !error && assets.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Asset ID</th>
                  <th className="px-4 py-3">Name & Manufacturer</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Location</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Health Score</th>
                  <th className="px-4 py-3">Failure Prob</th>
                  <th className="px-4 py-3">Est. RUL</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {assets.map((asset) => (
                  <tr key={asset.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      <Link to={`/assets/${asset.id}`} className="text-[#2563EB] hover:underline">
                        {asset.asset_code}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{asset.name}</div>
                      <div className="text-[11px] text-slate-500">
                        {asset.manufacturer} · {asset.model_number}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{asset.asset_type}</td>
                    <td className="px-4 py-3 text-slate-600">
                      <div>{asset.building}</div>
                      <div className="text-[11px] text-slate-400">{asset.location}</div>
                    </td>
                    <td className="px-4 py-3">
                      <StatusPill value={asset.operational_status} />
                    </td>
                    <td className="px-4 py-3">
                      <HealthBadge score={asset.health_score} status={asset.prediction_status} />
                    </td>
                    <td className="px-4 py-3 tabular-nums font-medium text-slate-800">
                      {asset.failure_probability != null
                        ? `${(asset.failure_probability * 100).toFixed(1)}%`
                        : 'Pending'}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-700">
                      {asset.predicted_rul_days != null
                        ? `${asset.predicted_rul_days.toFixed(0)} days`
                        : 'Pending'}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Link
                          to={`/assets/${asset.id}`}
                          className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100"
                          title="View Details"
                        >
                          <Eye className="h-3.5 w-3.5" />
                        </Link>
                        {isAdmin && (
                          <>
                            <button
                              onClick={() => openEditModal(asset)}
                              className="rounded-md border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100"
                              title="Edit Asset"
                            >
                              <Pencil className="h-3.5 w-3.5" />
                            </button>
                            <button
                              onClick={() => setDeleteTarget(asset)}
                              className="rounded-md border border-red-200 p-1.5 text-red-600 hover:bg-red-50"
                              title="Delete Asset"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </>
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

      {/* Create / Edit Asset Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-xl rounded-xl border border-slate-200 bg-white p-6 shadow-xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-semibold text-slate-900">
                {editingAsset ? `Edit ${editingAsset.asset_code}` : 'Register New Asset'}
              </h3>
              <button onClick={() => setModalOpen(false)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSubmit(onSubmit)} className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <div>
                <label className="font-semibold text-slate-700">Asset Code *</label>
                <input
                  {...register('asset_code')}
                  disabled={!!editingAsset}
                  placeholder="e.g. PUMP-005"
                  className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 disabled:bg-slate-100"
                />
                {errors.asset_code && <p className="mt-1 text-red-600">{errors.asset_code.message}</p>}
              </div>

              <div>
                <label className="font-semibold text-slate-700">Asset Type *</label>
                <select {...register('asset_type')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2">
                  <option value="Pump">Pump</option>
                  <option value="Chiller">Chiller</option>
                  <option value="Generator">Generator</option>
                  <option value="AHU">AHU</option>
                  <option value="Elevator">Elevator</option>
                </select>
              </div>

              <div className="sm:col-span-2">
                <label className="font-semibold text-slate-700">Asset Name *</label>
                <input {...register('name')} placeholder="Secondary Chilled Water Pump" className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
                {errors.name && <p className="mt-1 text-red-600">{errors.name.message}</p>}
              </div>

              <div>
                <label className="font-semibold text-slate-700">Building *</label>
                <input {...register('building')} placeholder="Central Plant" className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
                {errors.building && <p className="mt-1 text-red-600">{errors.building.message}</p>}
              </div>

              <div>
                <label className="font-semibold text-slate-700">Location *</label>
                <input {...register('location')} placeholder="Bay 2, Basement" className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
                {errors.location && <p className="mt-1 text-red-600">{errors.location.message}</p>}
              </div>

              <div>
                <label className="font-semibold text-slate-700">Manufacturer *</label>
                <input {...register('manufacturer')} placeholder="Grundfos" className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
                {errors.manufacturer && <p className="mt-1 text-red-600">{errors.manufacturer.message}</p>}
              </div>

              <div>
                <label className="font-semibold text-slate-700">Model Number *</label>
                <input {...register('model_number')} placeholder="CR-95-3" className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
                {errors.model_number && <p className="mt-1 text-red-600">{errors.model_number.message}</p>}
              </div>

              <div>
                <label className="font-semibold text-slate-700">Serial Number *</label>
                <input {...register('serial_number')} placeholder="SN-GF-9050" className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
                {errors.serial_number && <p className="mt-1 text-red-600">{errors.serial_number.message}</p>}
              </div>

              <div>
                <label className="font-semibold text-slate-700">Installation Date *</label>
                <input type="date" {...register('installation_date')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
              </div>

              <div>
                <label className="font-semibold text-slate-700">Simulator Profile</label>
                <select {...register('simulation_profile')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2">
                  <option value="healthy">Healthy</option>
                  <option value="degrading">Degrading</option>
                  <option value="critical">Critical</option>
                </select>
              </div>

              <div className="sm:col-span-2">
                <label className="font-semibold text-slate-700">Description</label>
                <textarea {...register('description')} rows={2} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
              </div>

              <div className="sm:col-span-2 flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-slate-200 px-4 py-2 font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="rounded-lg bg-[#2563EB] px-4 py-2 font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  {isSubmitting ? 'Saving...' : editingAsset ? 'Update Asset' : 'Register Asset'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete Asset"
        description={`Are you sure you want to delete ${deleteTarget?.asset_code} (${deleteTarget?.name})? This permanently removes all associated readings, predictions, alerts, and work orders.`}
        confirmLabel="Delete Asset"
        destructive
        loading={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
};
