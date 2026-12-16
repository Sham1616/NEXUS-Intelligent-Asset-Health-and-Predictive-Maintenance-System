import React, { useEffect, useState } from 'react';
import { Cpu, Play, Square, Zap } from 'lucide-react';
import { ErrorBanner, LoadingState } from '../components/ui/States';
import { useAuth } from '../contexts/AuthContext';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import { sensorService, simulatorService } from '../services/nexusApi';
import type { SensorConfig, SimulatorStatus } from '../types';
import { formatDateTime, formatSensorLabel } from '../utils/formatters';

export const SettingsPage: React.FC = () => {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [simStatus, setSimStatus] = useState<SimulatorStatus | null>(null);
  const [configs, setConfigs] = useState<SensorConfig[]>([]);
  const [intervalSec, setIntervalSec] = useState(15);
  const [busy, setBusy] = useState(false);

  const isAdmin = user?.role === 'admin';

  const load = async () => {
    setError(null);
    try {
      const [sim, cfgs] = await Promise.all([
        simulatorService.status(),
        sensorService.getConfigs(),
      ]);
      setSimStatus(sim);
      setIntervalSec(sim.interval_seconds);
      setConfigs(cfgs);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load simulator and sensor configurations.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleRunOnce = async () => {
    setBusy(true);
    try {
      const res = await simulatorService.runOnce();
      setSimStatus(res.status);
      showToast(res.message, 'success');
    } catch (err) {
      showToast(extractApiError(err, 'Failed to run simulation cycle.'), 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleStart = async () => {
    setBusy(true);
    try {
      setSimStatus(await simulatorService.start(intervalSec));
      showToast('Background sensor simulator started.', 'success');
    } catch (err) {
      showToast(extractApiError(err, 'Failed to start simulator.'), 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleStop = async () => {
    setBusy(true);
    try {
      setSimStatus(await simulatorService.stop());
      showToast('Background sensor simulator stopped.', 'info');
    } catch (err) {
      showToast(extractApiError(err, 'Failed to stop simulator.'), 'error');
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <LoadingState message="Loading system settings..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      {/* Sensor Simulator Controls */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Cpu className="h-4 w-4 text-[#2563EB]" />
              Python Sensor Telemetry Simulator
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Generates gradual healthy, degrading, and critical telemetry across all monitored assets and triggers ML predictions.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={handleRunOnce}
              disabled={busy}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Zap className="h-3.5 w-3.5 text-amber-600" />
              Run Single Cycle
            </button>
            {isAdmin && !simStatus?.running && (
              <>
                <input
                  type="number"
                  min={3}
                  max={300}
                  value={intervalSec}
                  onChange={(e) => setIntervalSec(Number(e.target.value))}
                  className="w-20 rounded-lg border border-slate-200 px-2.5 py-2 text-xs"
                  title="Interval in seconds"
                />
                <button
                  onClick={handleStart}
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#16A34A] px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  <Play className="h-3.5 w-3.5" />
                  Start Continuous
                </button>
              </>
            )}
            {isAdmin && simStatus?.running && (
              <button
                onClick={handleStop}
                disabled={busy}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#DC2626] px-3.5 py-2 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
              >
                <Square className="h-3.5 w-3.5" />
                Stop Simulator
              </button>
            )}
          </div>
        </div>

        {simStatus && (
          <div className="mt-4 grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-slate-500">State</div>
              <div className={`mt-1 font-bold ${simStatus.running ? 'text-emerald-600' : 'text-slate-700'}`}>
                {simStatus.running ? 'Running' : 'Idle'}
              </div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-slate-500">Interval</div>
              <div className="mt-1 font-bold tabular-nums">{simStatus.interval_seconds}s</div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-slate-500">Cycles Completed</div>
              <div className="mt-1 font-bold tabular-nums">{simStatus.cycles_completed}</div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-slate-500">Last Batch Size</div>
              <div className="mt-1 font-bold tabular-nums">{simStatus.last_readings_generated} readings</div>
            </div>
            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
              <div className="text-slate-500">Last Run</div>
              <div className="mt-1 font-medium">{formatDateTime(simStatus.last_run_at)}</div>
            </div>
          </div>
        )}
      </div>

      {/* Asset-Specific Sensor Thresholds */}
      <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
        <div className="border-b border-slate-100 px-5 py-3.5">
          <h3 className="text-sm font-semibold text-slate-900">
            Asset-Specific Operating Rules & Sensor Thresholds
          </h3>
          <p className="text-xs text-slate-500">
            Physical validation bounds and warning/critical thresholds tailored per asset category.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase border-b border-slate-200">
              <tr>
                <th className="px-4 py-2.5">Asset Type</th>
                <th className="px-4 py-2.5">Sensor</th>
                <th className="px-4 py-2.5">Physical Bounds</th>
                <th className="px-4 py-2.5">Normal Range</th>
                <th className="px-4 py-2.5">Warning Max</th>
                <th className="px-4 py-2.5">Critical Max</th>
                <th className="px-4 py-2.5">Stale Limit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {configs.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50">
                  <td className="px-4 py-2.5 font-semibold text-slate-900">{c.asset_type}</td>
                  <td className="px-4 py-2.5 text-slate-700">{formatSensorLabel(c.sensor_type)}</td>
                  <td className="px-4 py-2.5 tabular-nums text-slate-600">
                    [{c.min_valid}, {c.max_valid}] {c.unit}
                  </td>
                  <td className="px-4 py-2.5 tabular-nums text-emerald-700 font-medium">
                    {c.normal_min} – {c.normal_max} {c.unit}
                  </td>
                  <td className="px-4 py-2.5 tabular-nums text-amber-700 font-medium">
                    {c.warning_max} {c.unit}
                  </td>
                  <td className="px-4 py-2.5 tabular-nums text-red-700 font-medium">
                    {c.critical_max} {c.unit}
                  </td>
                  <td className="px-4 py-2.5 tabular-nums text-slate-500">
                    {c.stale_threshold_minutes} min
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
