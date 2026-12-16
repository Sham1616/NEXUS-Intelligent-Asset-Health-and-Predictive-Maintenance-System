import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  BrainCircuit,
  Clock,
  RefreshCw,
  Sparkles,
  Wrench,
} from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ErrorBanner, LoadingState } from '../components/ui/States';
import { HealthBadge, SeverityBadge, StatusPill } from '../components/ui/StatusBadge';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import {
  alertService,
  assetService,
  predictionService,
  sensorService,
  workOrderService,
} from '../services/nexusApi';
import type {
  Alert,
  Asset,
  AssetSensorSummary,
  MaintenanceRecord,
  Prediction,
  SensorReading,
  WorkOrder,
} from '../types';
import { formatDate, formatDateTime, formatSensorLabel } from '../utils/formatters';

export const AssetDetailPage: React.FC = () => {
  const { id } = useParams();
  const assetId = Number(id);
  const { user } = useAuth();
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runningPred, setRunningPred] = useState(false);

  const [asset, setAsset] = useState<Asset | null>(null);
  const [sensorSummary, setSensorSummary] = useState<AssetSensorSummary | null>(null);
  const [history, setHistory] = useState<SensorReading[]>([]);
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [maintHistory, setMaintHistory] = useState<MaintenanceRecord[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([]);

  // Quick ingest state
  const [ingestSensor, setIngestSensor] = useState('temperature');
  const [ingestValue, setIngestValue] = useState('');
  const [ingesting, setIngesting] = useState(false);

  const canManage = user?.role === 'admin' || user?.role === 'maintenance_manager';

  const loadAll = async () => {
    setError(null);
    try {
      const [a, sSum, sHist, pred, maint, wos] = await Promise.all([
        assetService.get(assetId),
        sensorService.getSummary(assetId),
        sensorService.getHistory(assetId, { limit: 100 }),
        predictionService.getForAsset(assetId),
        assetService.getMaintenanceHistory(assetId),
        workOrderService.list({ asset_id: assetId }),
      ]);
      setAsset(a);
      setSensorSummary(sSum);
      setHistory(sHist);
      setPrediction(pred);
      setMaintHistory(maint);
      setWorkOrders(wos);
      if (canManage) {
        const al = await alertService.list({ asset_id: assetId });
        setAlerts(al);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load asset diagnostics.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (assetId) loadAll();
  }, [assetId]);

  const handleRunPrediction = async () => {
    setRunningPred(true);
    try {
      const pred = await predictionService.runForAsset(assetId);
      setPrediction(pred);
      showToast(
        pred.status === 'insufficient_data'
          ? 'Prediction unavailable: insufficient sensor history.'
          : 'ML prediction & recommendation updated.',
        pred.status === 'insufficient_data' ? 'info' : 'success'
      );
      await loadAll();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to run prediction.'), 'error');
    } finally {
      setRunningPred(false);
    }
  };

  const handleIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    const num = Number(ingestValue);
    if (Number.isNaN(num)) {
      showToast('Enter a valid numeric sensor value.', 'error');
      return;
    }
    setIngesting(true);
    try {
      await sensorService.ingestSingle({
        asset_id: assetId,
        sensor_type: ingestSensor,
        value: num,
      });
      showToast('Sensor reading ingested and evaluated.', 'success');
      setIngestValue('');
      await loadAll();
    } catch (err) {
      showToast(extractApiError(err, 'Reading rejected by validation rules.'), 'error');
    } finally {
      setIngesting(false);
    }
  };

  if (loading) return <LoadingState message="Loading asset diagnostics..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadAll} />;
  if (!asset || !prediction || !sensorSummary) return null;

  const chartSeries = (() => {
    const map: Record<string, Record<string, number | string>> = {};
    for (const r of [...history].reverse()) {
      const t = formatDateTime(r.timestamp);
      if (!map[t]) map[t] = { time: t };
      map[t][r.sensor_type] = r.value;
    }
    return Object.values(map).slice(-15);
  })();

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to={user?.role === 'technician' ? '/technician' : '/assets'}
            className="rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-xl font-bold text-slate-900">{asset.asset_code}</h2>
              <StatusPill value={asset.operational_status} />
              <HealthBadge score={prediction.health_score} status={prediction.status} />
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {asset.name} · {asset.asset_type} · {asset.building} ({asset.location})
            </p>
          </div>
        </div>

        {canManage && (
          <button
            onClick={handleRunPrediction}
            disabled={runningPred}
            className="inline-flex items-center gap-2 rounded-lg bg-[#2563EB] px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${runningPred ? 'animate-spin' : ''}`} />
            {runningPred ? 'Analyzing...' : 'Run ML Prediction'}
          </button>
        )}
      </div>

      {/* Edge Case Banners: Insufficient Data / Stale Readings */}
      {prediction.status === 'insufficient_data' && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <div className="font-semibold flex items-center gap-2">
            <Clock className="h-4 w-4 text-amber-600" />
            Insufficient Sensor Data — Prediction Unavailable
          </div>
          <p className="mt-1 text-xs text-amber-800">{prediction.status_message}</p>
        </div>
      )}

      {sensorSummary.is_stale && prediction.status !== 'insufficient_data' && (
        <div className="rounded-xl border border-orange-200 bg-orange-50 p-4 text-sm text-orange-900">
          <div className="font-semibold flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-orange-600" />
            Stale Telemetry Detected
          </div>
          <p className="mt-1 text-xs text-orange-800">
            {sensorSummary.stale_reason} Last received reading: {formatDateTime(sensorSummary.last_sensor_at)}.
          </p>
        </div>
      )}

      {/* Top Metrics & Asset Metadata */}
      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium text-slate-500">Health Score</div>
          <div className="mt-2 text-3xl font-bold tabular-nums text-slate-900">
            {prediction.health_score != null ? `${prediction.health_score.toFixed(1)} / 100` : 'N/A'}
          </div>
          <div className="mt-1 text-xs text-slate-500">
            Status: {prediction.health_status || 'Waiting for readings'}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium text-slate-500">Failure Probability</div>
          <div className="mt-2 text-3xl font-bold tabular-nums text-slate-900">
            {prediction.failure_probability != null
              ? `${(prediction.failure_probability * 100).toFixed(1)}%`
              : 'N/A'}
          </div>
          <div className="mt-1 text-xs text-slate-500">
            Risk Level: {prediction.failure_risk_label || 'Unavailable'}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-xs font-medium text-slate-500">Estimated Remaining Useful Life</div>
          <div className="mt-2 text-3xl font-bold tabular-nums text-slate-900">
            {prediction.predicted_rul_days != null
              ? `${prediction.predicted_rul_days.toFixed(0)} days`
              : 'N/A'}
          </div>
          <div className="mt-1 text-[11px] text-slate-400">
            Estimate from training patterns; not a guaranteed failure date.
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs space-y-1.5">
          <div className="font-semibold text-slate-800">Asset Specifications</div>
          <div className="flex justify-between"><span className="text-slate-500">Manufacturer</span><span>{asset.manufacturer}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Model / Serial</span><span>{asset.model_number} · {asset.serial_number}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Installed</span><span>{formatDate(asset.installation_date)}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Last Maintenance</span><span>{formatDate(asset.last_maintenance_date)}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Last Telemetry</span><span>{formatDateTime(sensorSummary.last_sensor_at)}</span></div>
        </div>
      </div>

      {/* Latest Sensor Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {['temperature', 'vibration', 'pressure', 'power_consumption', 'runtime_hours'].map((sType) => {
          const reading = sensorSummary.latest_readings[sType];
          return (
            <div
              key={sType}
              className={`rounded-xl border p-3.5 bg-white ${
                reading?.is_anomaly ? 'border-red-300 bg-red-50/40' : 'border-slate-200'
              }`}
            >
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span>{formatSensorLabel(sType)}</span>
                {reading?.is_late && (
                  <span className="text-[10px] font-semibold text-amber-600">LATE</span>
                )}
              </div>
              <div className="mt-1.5 text-lg font-bold tabular-nums text-slate-900">
                {reading ? `${reading.value} ${reading.unit}` : 'Missing'}
              </div>
              <div className="mt-1 text-[10px] text-slate-400">
                {reading ? formatDateTime(reading.timestamp) : 'No readings'}
              </div>
            </div>
          );
        })}
      </div>

      {/* Explanation + AI Recommendation */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <BrainCircuit className="h-4 w-4 text-[#2563EB]" />
              Prediction Explanation
            </h3>
            {prediction.explanation_method && (
              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                Method: {prediction.explanation_method === 'shap' ? 'SHAP TreeExplainer' : 'Feature Deviation'}
              </span>
            )}
          </div>
          {prediction.contributing_factors.length === 0 ? (
            <p className="mt-3 text-xs text-slate-500">
              No contributing factors available until sufficient telemetry is ingested.
            </p>
          ) : (
            <ul className="mt-3 space-y-2.5">
              {prediction.contributing_factors.map((f, idx) => (
                <li key={idx} className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs">
                  <div className="flex items-center justify-between font-semibold text-slate-800">
                    <span>{formatSensorLabel(f.feature)}</span>
                    <span
                      className={`tabular-nums ${
                        f.direction === 'risk_increasing' ? 'text-red-600' : 'text-emerald-600'
                      }`}
                    >
                      {f.direction === 'risk_increasing' ? '+' : ''}
                      {f.impact.toFixed(3)}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-600">{f.description}</p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#2563EB]" />
                AI Maintenance Recommendation
              </h3>
              {prediction.recommendation_source && (
                <span className="rounded-md bg-blue-50 border border-blue-200 px-2 py-0.5 text-[11px] font-medium text-blue-700">
                  Engine: {prediction.recommendation_source === 'llm' ? 'External LLM' : 'Rule-Based Fallback'}
                </span>
              )}
            </div>
            <p className="mt-3 rounded-lg border border-slate-100 bg-slate-50 p-4 text-sm text-slate-800 leading-relaxed">
              {prediction.recommendation_text || 'No recommendation available yet.'}
            </p>
          </div>

          {canManage && (
            <form onSubmit={handleIngest} className="mt-4 border-t border-slate-100 pt-4">
              <div className="text-xs font-semibold text-slate-700 mb-2">
                Ingest Single Sensor Reading
              </div>
              <div className="flex flex-wrap gap-2">
                <select
                  value={ingestSensor}
                  onChange={(e) => setIngestSensor(e.target.value)}
                  className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs"
                >
                  <option value="temperature">Temperature (°C)</option>
                  <option value="vibration">Vibration (mm/s)</option>
                  <option value="pressure">Pressure (bar)</option>
                  <option value="power_consumption">Power (kW)</option>
                  <option value="runtime_hours">Runtime (hrs)</option>
                </select>
                <input
                  type="number"
                  step="any"
                  value={ingestValue}
                  onChange={(e) => setIngestValue(e.target.value)}
                  placeholder="Value"
                  className="w-28 rounded-lg border border-slate-200 px-3 py-1.5 text-xs"
                />
                <button
                  type="submit"
                  disabled={ingesting}
                  className="rounded-lg bg-[#101827] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {ingesting ? 'Sending...' : 'Submit Reading'}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>

      {/* Historical Sensor Trend Chart */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
          <Activity className="h-4 w-4 text-[#2563EB]" />
          Historical Sensor Trend
        </h3>
        <div className="h-64 mt-3">
          {chartSeries.length === 0 ? (
            <div className="flex h-full items-center justify-center text-xs text-slate-400">
              No historical sensor readings available for this asset.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="time" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Line type="monotone" dataKey="temperature" name="Temp (°C)" stroke="#DC2626" strokeWidth={2} />
                <Line type="monotone" dataKey="vibration" name="Vibration (mm/s)" stroke="#D97706" strokeWidth={2} />
                <Line type="monotone" dataKey="pressure" name="Pressure (bar)" stroke="#2563EB" strokeWidth={2} />
                <Line type="monotone" dataKey="power_consumption" name="Power (kW)" stroke="#16A34A" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Related Alerts, Work Orders & Maintenance History */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">
            Related Alerts & Work Orders
          </h3>
          <div className="space-y-3 text-xs">
            {alerts.map((al) => (
              <div key={al.id} className="flex items-center justify-between rounded-lg border border-slate-100 p-3">
                <div>
                  <div className="flex items-center gap-2">
                    <SeverityBadge severity={al.severity} />
                    <span className="font-semibold text-slate-900">{al.title}</span>
                  </div>
                  <p className="mt-1 text-slate-600">{al.description}</p>
                </div>
                <StatusPill value={al.status} />
              </div>
            ))}
            {workOrders.map((wo) => (
              <div key={wo.id} className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div>
                  <div className="font-semibold text-slate-900">{wo.work_order_number} · {wo.title}</div>
                  <div className="text-slate-500 mt-0.5">
                    Assigned: {wo.assigned_technician_name || 'Unassigned'}
                  </div>
                </div>
                <StatusPill value={wo.status} />
              </div>
            ))}
            {alerts.length === 0 && workOrders.length === 0 && (
              <p className="text-slate-400">No alerts or work orders for this asset.</p>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-3 flex items-center gap-2">
            <Wrench className="h-4 w-4 text-slate-600" />
            Maintenance History
          </h3>
          {maintHistory.length === 0 ? (
            <p className="text-xs text-slate-400">No completed maintenance records yet.</p>
          ) : (
            <div className="space-y-3 text-xs">
              {maintHistory.map((m) => (
                <div key={m.id} className="rounded-lg border border-slate-100 p-3">
                  <div className="flex items-center justify-between font-semibold text-slate-900">
                    <span>{m.maintenance_type}</span>
                    <span className="text-slate-400 font-normal">{formatDateTime(m.performed_at)}</span>
                  </div>
                  <p className="mt-1 text-slate-700">{m.summary}</p>
                  <div className="mt-1.5 text-[11px] text-slate-500">
                    Technician: {m.performed_by_name || '—'} · Downtime: {m.downtime_hours}h
                    {m.parts_replaced ? ` · Parts: ${m.parts_replaced}` : ''}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
