import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  HeartPulse,
  Play,
  ServerCog,
  ShieldAlert,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ErrorBanner, LoadingState } from '../components/ui/States';
import { HealthBadge, SeverityBadge, StatusPill } from '../components/ui/StatusBadge';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import {
  alertService,
  assetService,
  dashboardService,
  predictionService,
  sensorService,
  simulatorService,
  workOrderService,
} from '../services/nexusApi';
import type {
  Alert,
  Asset,
  DashboardSummary,
  FailureRiskBucket,
  HealthDistributionBucket,
  HealthTrendPoint,
  MaintenanceActivityPoint,
  Prediction,
  SensorReading,
  WorkOrder,
} from '../types';
import { formatDateTime } from '../utils/formatters';

export const DashboardPage: React.FC = () => {
  const { showToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runningSim, setRunningSim] = useState(false);

  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [healthDist, setHealthDist] = useState<HealthDistributionBucket[]>([]);
  const [healthTrends, setHealthTrends] = useState<HealthTrendPoint[]>([]);
  const [riskDist, setRiskDist] = useState<FailureRiskBucket[]>([]);
  const [maintActivity, setMaintActivity] = useState<MaintenanceActivityPoint[]>([]);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([]);
  const [predictions, setPredictions] = useState<Prediction[]>([]);
  const [sensorTrendAssetId, setSensorTrendAssetId] = useState<number | null>(null);
  const [sensorReadings, setSensorReadings] = useState<SensorReading[]>([]);

  const loadDashboard = async () => {
    setError(null);
    try {
      const [sum, dist, trends, risk, activity, assetRes, alertRes, woRes, predRes] =
        await Promise.all([
          dashboardService.getSummary(),
          dashboardService.getHealthDistribution(),
          dashboardService.getHealthTrends(14),
          dashboardService.getFailureRiskDistribution(),
          dashboardService.getMaintenanceActivity(14),
          assetService.list({ page: 1, page_size: 100 }),
          alertService.list(),
          workOrderService.list(),
          predictionService.listAll(),
        ]);
      setSummary(sum);
      setHealthDist(dist);
      setHealthTrends(trends);
      setRiskDist(risk);
      setMaintActivity(activity);
      setAssets(assetRes.items);
      setAlerts(alertRes);
      setWorkOrders(woRes);
      setPredictions(predRes);

      const defaultAsset =
        assetRes.items.find((a) => a.health_score != null && a.health_score < 60) ||
        assetRes.items.find((a) => a.health_score != null);
      if (defaultAsset && !sensorTrendAssetId) {
        setSensorTrendAssetId(defaultAsset.id);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load dashboard telemetry.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  useEffect(() => {
    if (!sensorTrendAssetId) return;
    sensorService
      .getHistory(sensorTrendAssetId, { limit: 60 })
      .then((rows) => setSensorReadings(rows))
      .catch(() => setSensorReadings([]));
  }, [sensorTrendAssetId]);

  const handleRunSimOnce = async () => {
    setRunningSim(true);
    try {
      const res = await simulatorService.runOnce();
      showToast(res.message, 'success');
      await loadDashboard();
    } catch (err) {
      showToast(extractApiError(err, 'Simulation run failed.'), 'error');
    } finally {
      setRunningSim(false);
    }
  };

  if (loading) return <LoadingState message="Loading plant health overview..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadDashboard} />;
  if (!summary) return null;

  // Pivot sensor readings by timestamp for multi-line chart
  const sensorChartData = (() => {
    const byTs: Record<string, Record<string, number | string>> = {};
    for (const r of [...sensorReadings].reverse()) {
      const label = formatDateTime(r.timestamp);
      if (!byTs[label]) byTs[label] = { time: label };
      byTs[label][r.sensor_type] = r.value;
    }
    return Object.values(byTs).slice(-12);
  })();

  const criticalAssets = assets
    .filter((a) => a.health_score != null && a.health_score < 70)
    .sort((a, b) => (a.health_score ?? 100) - (b.health_score ?? 100))
    .slice(0, 6);

  const upcomingFailures = predictions
    .filter((p) => p.status !== 'insufficient_data' && (p.failure_probability ?? 0) >= 0.35)
    .sort((a, b) => (b.failure_probability ?? 0) - (a.failure_probability ?? 0))
    .slice(0, 6);

  const recentAlerts = alerts.slice(0, 6);
  const recentWOs = workOrders.slice(0, 6);

  return (
    <div className="space-y-6">
      {/* Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-slate-500">
            Real-time industrial asset health, ML risk scoring, and automated maintenance orchestration.
          </p>
        </div>
        <button
          onClick={handleRunSimOnce}
          disabled={runningSim}
          className="inline-flex items-center gap-2 rounded-lg bg-[#2563EB] px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" />
          {runningSim ? 'Running Simulation...' : 'Simulate Telemetry Cycle'}
        </button>
      </div>

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-4">
        <KpiCard
          label="Total Assets"
          value={summary.total_assets}
          icon={<ServerCog className="h-4 w-4 text-slate-600" />}
          sub={`${summary.insufficient_data_assets} awaiting data`}
        />
        <KpiCard
          label="Healthy Assets"
          value={summary.healthy_assets}
          icon={<CheckCircle2 className="h-4 w-4 text-[#16A34A]" />}
          valueClass="text-[#16A34A]"
          sub="Score 80–100"
        />
        <KpiCard
          label="Watch / Attention"
          value={summary.watch_assets}
          icon={<HeartPulse className="h-4 w-4 text-[#D97706]" />}
          valueClass="text-[#D97706]"
          sub="Score 50–79"
        />
        <KpiCard
          label="Critical Assets"
          value={summary.critical_assets}
          icon={<ShieldAlert className="h-4 w-4 text-[#DC2626]" />}
          valueClass="text-[#DC2626]"
          sub="Score < 50"
        />
        <KpiCard
          label="Active Alerts"
          value={summary.active_alerts}
          icon={<AlertTriangle className="h-4 w-4 text-[#D97706]" />}
          sub={`${summary.critical_alerts} critical`}
        />
        <KpiCard
          label="Open Work Orders"
          value={summary.open_work_orders + summary.in_progress_work_orders}
          icon={<ClipboardCheck className="h-4 w-4 text-[#2563EB]" />}
          sub={`${summary.completed_work_orders_30d} completed (30d)`}
        />
      </div>

      {/* Charts Row 1: Health Distribution, Health Score Trends, Failure Risk Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-900">Asset Health Distribution</h2>
          <p className="text-xs text-slate-500">Current fleet status across health bands</p>
          <div className="h-56 mt-3">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={healthDist}
                  dataKey="count"
                  nameKey="label"
                  innerRadius={52}
                  outerRadius={78}
                  paddingAngle={3}
                >
                  {healthDist.map((entry) => (
                    <Cell key={entry.label} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-900">Health Score & Risk Trends</h2>
          <p className="text-xs text-slate-500">Average fleet health vs. failure probability (%)</p>
          <div className="h-56 mt-3">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={healthTrends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="timestamp" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Area
                  type="monotone"
                  dataKey="avg_health_score"
                  name="Avg Health"
                  stroke="#16A34A"
                  fill="#DCFCE7"
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="avg_failure_probability"
                  name="Avg Risk %"
                  stroke="#DC2626"
                  fill="#FEE2E2"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-900">Failure Risk Distribution</h2>
          <p className="text-xs text-slate-500">ML-classified asset failure probability tiers</p>
          <div className="h-56 mt-3">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={riskDist}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="risk_level" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Assets" radius={[6, 6, 0, 0]}>
                  {riskDist.map((entry) => (
                    <Cell
                      key={entry.risk_level}
                      fill={
                        entry.risk_level === 'Critical'
                          ? '#DC2626'
                          : entry.risk_level === 'High'
                          ? '#EA580C'
                          : entry.risk_level === 'Medium'
                          ? '#D97706'
                          : '#16A34A'
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2: Live Sensor Trends + Maintenance Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                <Activity className="h-4 w-4 text-[#2563EB]" />
                Sensor Telemetry Trends
              </h2>
              <p className="text-xs text-slate-500">Temperature (°C), Vibration (mm/s), and Pressure (bar)</p>
            </div>
            <select
              value={sensorTrendAssetId ?? ''}
              onChange={(e) => setSensorTrendAssetId(Number(e.target.value))}
              className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700"
            >
              {assets
                .filter((a) => a.health_score !== null)
                .map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.asset_code} — {a.name}
                  </option>
                ))}
            </select>
          </div>
          <div className="h-60 mt-3">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={sensorChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="time" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Line type="monotone" dataKey="temperature" name="Temp (°C)" stroke="#DC2626" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="vibration" name="Vibration (mm/s)" stroke="#D97706" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="pressure" name="Pressure (bar)" stroke="#2563EB" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold text-slate-900">Maintenance Activity</h2>
          <p className="text-xs text-slate-500">Completed work orders & resolved alerts</p>
          <div className="h-60 mt-3">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={maintActivity}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="period" tick={{ fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="work_orders_completed" name="WOs Completed" fill="#2563EB" radius={[4, 4, 0, 0]} />
                <Bar dataKey="alerts_resolved" name="Alerts Resolved" fill="#16A34A" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Tables Row: Critical Assets, Upcoming Predicted Failures, Recent Alerts, Recent Work Orders */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
            <h2 className="text-sm font-semibold text-slate-900">Critical & Watch Assets</h2>
            <Link to="/assets" className="text-xs font-medium text-[#2563EB] hover:underline">
              All assets
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase">
                <tr>
                  <th className="px-4 py-2.5">Asset</th>
                  <th className="px-4 py-2.5">Type</th>
                  <th className="px-4 py-2.5">Health</th>
                  <th className="px-4 py-2.5">RUL</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {criticalAssets.map((a) => (
                  <tr key={a.id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 font-medium text-slate-900">
                      <Link to={`/assets/${a.id}`} className="text-[#2563EB] hover:underline">
                        {a.asset_code}
                      </Link>
                      <div className="text-[11px] text-slate-500 font-normal">{a.name}</div>
                    </td>
                    <td className="px-4 py-2.5 text-slate-600">{a.asset_type}</td>
                    <td className="px-4 py-2.5">
                      <HealthBadge score={a.health_score} status={a.prediction_status} />
                    </td>
                    <td className="px-4 py-2.5 tabular-nums text-slate-700">
                      {a.predicted_rul_days != null ? `${a.predicted_rul_days.toFixed(0)}d` : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
            <h2 className="text-sm font-semibold text-slate-900">Upcoming Predicted Failures</h2>
            <Link to="/predictions" className="text-xs font-medium text-[#2563EB] hover:underline">
              Predictions
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase">
                <tr>
                  <th className="px-4 py-2.5">Asset</th>
                  <th className="px-4 py-2.5">Failure Prob</th>
                  <th className="px-4 py-2.5">Est. RUL</th>
                  <th className="px-4 py-2.5">Top Driver</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {upcomingFailures.map((p) => (
                  <tr key={p.asset_id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 font-medium">
                      <Link to={`/assets/${p.asset_id}`} className="text-[#2563EB] hover:underline">
                        {p.asset_code}
                      </Link>
                    </td>
                    <td className="px-4 py-2.5 tabular-nums font-semibold text-red-600">
                      {p.failure_probability != null ? `${(p.failure_probability * 100).toFixed(0)}%` : '—'}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums text-slate-700">
                      {p.predicted_rul_days != null ? `${p.predicted_rul_days.toFixed(0)} days` : '—'}
                    </td>
                    <td className="px-4 py-2.5 text-slate-600 truncate max-w-[200px]">
                      {p.contributing_factors[0]?.feature.replace('_', ' ') || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
            <h2 className="text-sm font-semibold text-slate-900">Recent Alerts</h2>
            <Link to="/alerts" className="text-xs font-medium text-[#2563EB] hover:underline">
              Manage alerts
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase">
                <tr>
                  <th className="px-4 py-2.5">Asset</th>
                  <th className="px-4 py-2.5">Severity</th>
                  <th className="px-4 py-2.5">Issue</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recentAlerts.map((al) => (
                  <tr key={al.id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 font-medium text-slate-900">{al.asset_code}</td>
                    <td className="px-4 py-2.5">
                      <SeverityBadge severity={al.severity} />
                    </td>
                    <td className="px-4 py-2.5 text-slate-600 truncate max-w-[220px]">
                      {al.title} {al.occurrence_count > 1 && `(${al.occurrence_count}x)`}
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusPill value={al.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
            <h2 className="text-sm font-semibold text-slate-900">Recent Work Orders</h2>
            <Link to="/work-orders" className="text-xs font-medium text-[#2563EB] hover:underline">
              All work orders
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase">
                <tr>
                  <th className="px-4 py-2.5">WO #</th>
                  <th className="px-4 py-2.5">Asset</th>
                  <th className="px-4 py-2.5">Technician</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recentWOs.map((wo) => (
                  <tr key={wo.id} className="hover:bg-slate-50">
                    <td className="px-4 py-2.5 font-medium text-slate-900">{wo.work_order_number}</td>
                    <td className="px-4 py-2.5 text-slate-700">{wo.asset_code}</td>
                    <td className="px-4 py-2.5 text-slate-600">{wo.assigned_technician_name || 'Unassigned'}</td>
                    <td className="px-4 py-2.5">
                      <StatusPill value={wo.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};

const KpiCard: React.FC<{
  label: string;
  value: number;
  icon: React.ReactNode;
  sub?: string;
  valueClass?: string;
}> = ({ label, value, icon, sub, valueClass = 'text-slate-900' }) => (
  <div className="rounded-xl border border-slate-200 bg-white p-4">
    <div className="flex items-center justify-between">
      <span className="text-xs font-medium text-slate-500">{label}</span>
      {icon}
    </div>
    <div className={`mt-2 text-2xl font-bold tabular-nums ${valueClass}`}>{value}</div>
    {sub && <div className="mt-1 text-[11px] text-slate-400">{sub}</div>}
  </div>
);
