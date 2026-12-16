import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, BrainCircuit, RefreshCw, Sparkles } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ErrorBanner, LoadingState } from '../components/ui/States';
import { HealthBadge } from '../components/ui/StatusBadge';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import { predictionService } from '../services/nexusApi';
import type { Prediction, PredictionHistoryPoint } from '../types';
import { formatDateTime, formatSensorLabel } from '../utils/formatters';

export const PredictionDetailPage: React.FC = () => {
  const { assetId } = useParams();
  const idNum = Number(assetId);
  const { showToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [history, setHistory] = useState<PredictionHistoryPoint[]>([]);
  const [running, setRunning] = useState(false);

  const load = async () => {
    setError(null);
    try {
      const [pred, hist] = await Promise.all([
        predictionService.getForAsset(idNum),
        predictionService.getHistory(idNum),
      ]);
      setPrediction(pred);
      setHistory(hist);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load prediction details.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (idNum) load();
  }, [idNum]);

  const handleRerun = async () => {
    setRunning(true);
    try {
      const pred = await predictionService.runForAsset(idNum);
      setPrediction(pred);
      showToast('Prediction updated.', 'success');
      await load();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to re-run prediction.'), 'error');
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <LoadingState message="Loading prediction explanation..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!prediction) return null;

  const factorChartData = prediction.contributing_factors.map((f) => ({
    name: formatSensorLabel(f.feature),
    impact: Number(Math.abs(f.impact).toFixed(4)),
    direction: f.direction,
  }));

  const trendData = history.map((h) => ({
    time: formatDateTime(h.predicted_at),
    health: h.health_score,
    rul: h.predicted_rul_days,
    riskPct: Number((h.failure_probability * 100).toFixed(1)),
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/predictions"
            className="rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-xl font-bold text-slate-900">
                Prediction Diagnostics — {prediction.asset_code}
              </h2>
              <HealthBadge score={prediction.health_score} status={prediction.status} />
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {prediction.asset_name} · {prediction.asset_type} · Model:{' '}
              {prediction.model_version || 'N/A'} · Explanation:{' '}
              {prediction.explanation_method || 'N/A'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Link
            to={`/assets/${prediction.asset_id}`}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Open Asset Profile
          </Link>
          <button
            onClick={handleRerun}
            disabled={running}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#2563EB] px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${running ? 'animate-spin' : ''}`} />
            {running ? 'Running...' : 'Re-run Prediction'}
          </button>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-xs text-slate-500">Failure Probability</div>
          <div className="mt-1.5 text-2xl font-bold tabular-nums text-slate-900">
            {prediction.failure_probability != null
              ? `${(prediction.failure_probability * 100).toFixed(1)}%`
              : 'N/A'}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-xs text-slate-500">Risk Category</div>
          <div className="mt-1.5 text-2xl font-bold text-slate-900">
            {prediction.failure_risk_label || 'Unavailable'}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-xs text-slate-500">Health Score</div>
          <div className="mt-1.5 text-2xl font-bold tabular-nums text-slate-900">
            {prediction.health_score != null ? `${prediction.health_score.toFixed(1)} / 100` : 'N/A'}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-xs text-slate-500">Estimated RUL</div>
          <div className="mt-1.5 text-2xl font-bold tabular-nums text-slate-900">
            {prediction.predicted_rul_days != null
              ? `${prediction.predicted_rul_days.toFixed(0)} days`
              : 'N/A'}
          </div>
          <p className="mt-1 text-[10px] text-slate-400">{prediction.rul_disclaimer}</p>
        </div>
      </div>

      {/* Charts: Feature Contributions & Historical RUL/Health Trend */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <BrainCircuit className="h-4 w-4 text-[#2563EB]" />
            Top Contributing Factors ({prediction.explanation_method || 'Explainability'})
          </h3>
          <div className="h-60 mt-3">
            {factorChartData.length === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-slate-400">
                Insufficient data for feature explanation.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={factorChartData} layout="vertical" margin={{ left: 24 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis dataKey="name" type="category" width={120} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="impact" name="Contribution Magnitude" radius={[0, 4, 4, 0]}>
                    {factorChartData.map((entry, idx) => (
                      <Cell
                        key={idx}
                        fill={entry.direction === 'risk_increasing' ? '#DC2626' : '#16A34A'}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900">Historical Health & RUL Trend</h3>
          <div className="h-60 mt-3">
            {trendData.length === 0 ? (
              <div className="flex h-full items-center justify-center text-xs text-slate-400">
                No historical prediction snapshots yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="time" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  <Line type="monotone" dataKey="health" name="Health Score" stroke="#16A34A" strokeWidth={2} />
                  <Line type="monotone" dataKey="riskPct" name="Failure Risk %" stroke="#DC2626" strokeWidth={2} />
                  <Line type="monotone" dataKey="rul" name="Est. RUL (days)" stroke="#2563EB" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      </div>

      {/* Factor Details + AI Maintenance Recommendation */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Factor Breakdown</h3>
          <ul className="space-y-2 text-xs">
            {prediction.contributing_factors.map((f, i) => (
              <li key={i} className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="font-semibold text-slate-900">{formatSensorLabel(f.feature)}</div>
                <p className="mt-1 text-slate-600">{f.description}</p>
              </li>
            ))}
          </ul>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-[#2563EB]" />
              AI Maintenance Recommendation
            </h3>
            <span className="rounded-md bg-blue-50 border border-blue-200 px-2 py-0.5 text-[11px] font-medium text-blue-700">
              {prediction.recommendation_source === 'llm' ? 'External LLM' : 'Rule-Based Fallback'}
            </span>
          </div>
          <p className="rounded-lg border border-slate-100 bg-slate-50 p-4 text-sm text-slate-800 leading-relaxed">
            {prediction.recommendation_text}
          </p>
        </div>
      </div>
    </div>
  );
};
