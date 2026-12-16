import React, { useEffect, useState } from 'react';
import { AlertTriangle, FileSpreadsheet, PlayCircle, Upload } from 'lucide-react';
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
import { EmptyState, ErrorBanner, LoadingState } from '../components/ui/States';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import { assetService, sensorService } from '../services/nexusApi';
import type {
  Asset,
  AssetSensorSummary,
  BulkIngestResult,
  RejectedReading,
  SensorReading,
} from '../types';
import { formatDateTime, formatSensorLabel } from '../utils/formatters';

export const SensorMonitoringPage: React.FC = () => {
  const { showToast } = useToast();
  const [assets, setAssets] = useState<Asset[]>([]);
  const [selectedAssetId, setSelectedAssetId] = useState<number | null>(null);
  const [sensorTypeFilter, setSensorTypeFilter] = useState<string>('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<AssetSensorSummary | null>(null);
  const [history, setHistory] = useState<SensorReading[]>([]);
  const [rejected, setRejected] = useState<RejectedReading[]>([]);

  // Manual ingest
  const [manualSensor, setManualSensor] = useState('temperature');
  const [manualValue, setManualValue] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // CSV upload
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [uploadingCsv, setUploadingCsv] = useState(false);
  const [csvResult, setCsvResult] = useState<BulkIngestResult | null>(null);

  const loadAssetsAndRejected = async () => {
    try {
      const [assetRes, rej] = await Promise.all([
        assetService.list({ page_size: 100 }),
        sensorService.getRejected(),
      ]);
      setAssets(assetRes.items);
      setRejected(rej);
      if (assetRes.items.length > 0 && selectedAssetId === null) {
        setSelectedAssetId(assetRes.items[0].id);
      }
    } catch (err) {
      setError(extractApiError(err, 'Failed to load sensor monitoring data.'));
    } finally {
      setLoading(false);
    }
  };

  const loadTelemetry = async (assetId: number) => {
    try {
      const [sum, hist, rej] = await Promise.all([
        sensorService.getSummary(assetId),
        sensorService.getHistory(assetId, {
          sensor_type: sensorTypeFilter || undefined,
          start_time: startDate ? new Date(startDate).toISOString() : undefined,
          end_time: endDate ? new Date(`${endDate}T23:59:59`).toISOString() : undefined,
          limit: 150,
        }),
        sensorService.getRejected(),
      ]);
      setSummary(sum);
      setHistory(hist);
      setRejected(rej);
    } catch (err) {
      showToast(extractApiError(err, 'Failed to fetch asset sensor history.'), 'error');
    }
  };

  useEffect(() => {
    loadAssetsAndRejected();
  }, []);

  useEffect(() => {
    if (selectedAssetId) {
      loadTelemetry(selectedAssetId);
    }
  }, [selectedAssetId, sensorTypeFilter, startDate, endDate]);

  const handleManualIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedAssetId) return;
    const val = Number(manualValue);
    if (manualValue === '' || Number.isNaN(val)) {
      showToast('Enter a valid numeric reading.', 'error');
      return;
    }
    setSubmitting(true);
    try {
      await sensorService.ingestSingle({
        asset_id: selectedAssetId,
        sensor_type: manualSensor,
        value: val,
      });
      showToast('Reading ingested successfully.', 'success');
      setManualValue('');
      await loadTelemetry(selectedAssetId);
    } catch (err) {
      showToast(extractApiError(err, 'Reading rejected by asset operating rules.'), 'error');
      await loadTelemetry(selectedAssetId);
    } finally {
      setSubmitting(false);
    }
  };

  const handleCsvUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!csvFile) {
      showToast('Select a CSV file first.', 'error');
      return;
    }
    setUploadingCsv(true);
    setCsvResult(null);
    try {
      const res = await sensorService.uploadCsv(csvFile);
      setCsvResult(res);
      showToast(
        `CSV processed: ${res.accepted_count} accepted, ${res.rejected_count} rejected, ${res.duplicate_count} duplicates.`,
        res.rejected_count > 0 ? 'info' : 'success'
      );
      if (selectedAssetId) await loadTelemetry(selectedAssetId);
    } catch (err) {
      showToast(extractApiError(err, 'CSV upload failed.'), 'error');
    } finally {
      setUploadingCsv(false);
    }
  };

  if (loading) return <LoadingState message="Loading sensor streams..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadAssetsAndRejected} />;

  const chartData = (() => {
    const grouped: Record<string, Record<string, number | string>> = {};
    for (const r of [...history].reverse()) {
      const label = formatDateTime(r.timestamp);
      if (!grouped[label]) grouped[label] = { time: label };
      grouped[label][r.sensor_type] = r.value;
    }
    return Object.values(grouped).slice(-20);
  })();

  return (
    <div className="space-y-6">
      {/* Filter Bar */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 flex flex-wrap items-end gap-4 text-xs">
        <div>
          <label className="block font-semibold text-slate-600 mb-1">Asset</label>
          <select
            value={selectedAssetId ?? ''}
            onChange={(e) => setSelectedAssetId(Number(e.target.value))}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 font-medium"
          >
            {assets.map((a) => (
              <option key={a.id} value={a.id}>
                {a.asset_code} — {a.name} ({a.asset_type})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block font-semibold text-slate-600 mb-1">Sensor Parameter</label>
          <select
            value={sensorTypeFilter}
            onChange={(e) => setSensorTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2"
          >
            <option value="">All Sensors</option>
            <option value="temperature">Temperature (°C)</option>
            <option value="vibration">Vibration (mm/s)</option>
            <option value="pressure">Pressure (bar)</option>
            <option value="power_consumption">Power Consumption (kW)</option>
            <option value="runtime_hours">Runtime Hours</option>
          </select>
        </div>

        <div>
          <label className="block font-semibold text-slate-600 mb-1">From Date</label>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5"
          />
        </div>

        <div>
          <label className="block font-semibold text-slate-600 mb-1">To Date</label>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5"
          />
        </div>

        {(startDate || endDate || sensorTypeFilter) && (
          <button
            onClick={() => {
              setStartDate('');
              setEndDate('');
              setSensorTypeFilter('');
            }}
            className="rounded-lg border border-slate-200 px-3 py-2 font-medium text-slate-600 hover:bg-slate-50"
          >
            Clear Filters
          </button>
        )}
      </div>

      {/* Stale & Missing Sensor Notice */}
      {summary && (summary.is_stale || summary.missing_core_sensors.length > 0) && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 flex items-center gap-3">
          <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
          <div>
            {summary.is_stale && <span className="font-semibold">{summary.stale_reason} </span>}
            {summary.missing_core_sensors.length > 0 && (
              <span>
                Missing core sensors: {summary.missing_core_sensors.map(formatSensorLabel).join(', ')}.
              </span>
            )}
          </div>
        </div>
      )}

      {/* Trend Chart */}
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Telemetry Trend — {summary?.asset_code}
            </h2>
            <p className="text-xs text-slate-500">
              Last received: {formatDateTime(summary?.last_sensor_at)}
            </p>
          </div>
        </div>
        <div className="h-64 mt-4">
          {chartData.length === 0 ? (
            <EmptyState
              title="No telemetry in selected window"
              description="Ingest sensor readings or adjust date filters to visualize trends."
            />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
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

      {/* Ingestion Forms: Single Reading + CSV Upload */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <PlayCircle className="h-4 w-4 text-[#2563EB]" />
            Manual Sensor Reading Ingestion
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Validated against {summary?.asset_type || 'asset'}-specific physical bounds. Invalid values are rejected and audited.
          </p>
          <form onSubmit={handleManualIngest} className="mt-4 flex flex-wrap gap-3 text-xs">
            <select
              value={manualSensor}
              onChange={(e) => setManualSensor(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2"
            >
              <option value="temperature">Temperature (°C)</option>
              <option value="vibration">Vibration (mm/s)</option>
              <option value="pressure">Pressure (bar)</option>
              <option value="power_consumption">Power Consumption (kW)</option>
              <option value="runtime_hours">Runtime Hours (hrs)</option>
            </select>
            <input
              type="number"
              step="any"
              value={manualValue}
              onChange={(e) => setManualValue(e.target.value)}
              placeholder="Sensor value"
              className="w-36 rounded-lg border border-slate-200 px-3 py-2"
            />
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-[#2563EB] px-4 py-2 font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {submitting ? 'Ingesting...' : 'Ingest Reading'}
            </button>
          </form>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-[#2563EB]" />
            Bulk CSV Telemetry Upload
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Required columns: <code className="bg-slate-100 px-1 rounded">asset_code,sensor_type,value</code> (optional: <code className="bg-slate-100 px-1 rounded">unit,timestamp</code>).
          </p>
          <form onSubmit={handleCsvUpload} className="mt-4 flex flex-wrap items-center gap-3 text-xs">
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
              className="text-xs text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-slate-700 hover:file:bg-slate-200"
            />
            <button
              type="submit"
              disabled={uploadingCsv}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#101827] px-4 py-2 font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" />
              {uploadingCsv ? 'Uploading...' : 'Upload CSV'}
            </button>
          </form>
          {csvResult && (
            <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
              Accepted: <strong>{csvResult.accepted_count}</strong> · Rejected:{' '}
              <strong className="text-red-600">{csvResult.rejected_count}</strong> · Duplicates:{' '}
              <strong>{csvResult.duplicate_count}</strong> · Late:{' '}
              <strong>{csvResult.late_count}</strong>
            </div>
          )}
        </div>
      </div>

      {/* Recent Readings & Rejected Audit Log */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="border-b border-slate-100 px-5 py-3.5">
            <h3 className="text-sm font-semibold text-slate-900">Recent Validated Readings</h3>
          </div>
          <div className="max-h-72 overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase sticky top-0">
                <tr>
                  <th className="px-4 py-2">Sensor</th>
                  <th className="px-4 py-2">Value</th>
                  <th className="px-4 py-2">Source</th>
                  <th className="px-4 py-2">Flags</th>
                  <th className="px-4 py-2">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.slice(0, 30).map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-2 font-medium text-slate-800">{formatSensorLabel(r.sensor_type)}</td>
                    <td className="px-4 py-2 tabular-nums font-semibold">
                      {r.value} {r.unit}
                    </td>
                    <td className="px-4 py-2 text-slate-500">{r.data_source}</td>
                    <td className="px-4 py-2">
                      {r.is_anomaly && (
                        <span className="mr-1 rounded bg-red-50 px-1.5 py-0.5 text-[10px] font-semibold text-red-700">
                          ANOMALY
                        </span>
                      )}
                      {r.is_late && (
                        <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700">
                          LATE
                        </span>
                      )}
                      {!r.is_anomaly && !r.is_late && <span className="text-slate-400">Normal</span>}
                    </td>
                    <td className="px-4 py-2 text-slate-500">{formatDateTime(r.timestamp)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
          <div className="border-b border-slate-100 px-5 py-3.5">
            <h3 className="text-sm font-semibold text-slate-900">Rejected Measurements Audit Log</h3>
          </div>
          <div className="max-h-72 overflow-y-auto">
            {rejected.length === 0 ? (
              <p className="p-5 text-xs text-slate-400">No rejected sensor readings recorded.</p>
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-500 uppercase sticky top-0">
                  <tr>
                    <th className="px-4 py-2">Asset</th>
                    <th className="px-4 py-2">Sensor / Raw</th>
                    <th className="px-4 py-2">Rejection Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rejected.map((rej) => (
                    <tr key={rej.id}>
                      <td className="px-4 py-2 font-medium text-slate-900">{rej.asset_code || 'Unknown'}</td>
                      <td className="px-4 py-2 text-slate-700">
                        {rej.sensor_type}: <span className="font-mono text-red-600">{rej.raw_value}</span>
                      </td>
                      <td className="px-4 py-2 text-slate-600">{rej.rejection_reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
