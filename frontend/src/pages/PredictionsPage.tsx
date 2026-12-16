import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BrainCircuit, RefreshCw, Sparkles } from 'lucide-react';
import { ErrorBanner, LoadingState } from '../components/ui/States';
import { HealthBadge } from '../components/ui/StatusBadge';
import { useToast } from '../contexts/ToastContext';
import { extractApiError } from '../services/api';
import { predictionService } from '../services/nexusApi';
import type { Prediction } from '../types';
import { formatDateTime } from '../utils/formatters';

export const PredictionsPage: React.FC = () => {
  const { showToast } = useToast();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [predictions, setPredictions] = useState<Prediction[]>([]);
  const [metrics, setMetrics] = useState<Record<string, any> | null>(null);
  const [runningAssetId, setRunningAssetId] = useState<number | null>(null);

  const loadData = async () => {
    setError(null);
    try {
      const [preds, mets] = await Promise.all([
        predictionService.listAll(),
        predictionService.getModelMetrics(),
      ]);
      setPredictions(preds);
      setMetrics(mets);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load ML predictions.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRerun = async (assetId: number) => {
    setRunningAssetId(assetId);
    try {
      await predictionService.runForAsset(assetId);
      showToast('Prediction refreshed.', 'success');
      await loadData();
    } catch (err) {
      showToast(extractApiError(err, 'Prediction run failed.'), 'error');
    } finally {
      setRunningAssetId(null);
    }
  };

  if (loading) return <LoadingState message="Loading ML failure predictions..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadData} />;

  return (
    <div className="space-y-6">
      {/* Model Evaluation Card */}
      {metrics && (
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                <BrainCircuit className="h-4 w-4 text-[#2563EB]" />
                Model Evaluation Summary ({metrics.model_version})
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                {metrics.dataset?.source} — {metrics.dataset?.limitation_note}
              </p>
            </div>
          </div>
          <div className="mt-4 grid grid-cols-2 sm:grid-cols-6 gap-3 text-xs">
            <MetricChip label="Accuracy" value={`${((metrics.classifier?.accuracy || 0) * 100).toFixed(1)}%`} />
            <MetricChip label="Precision" value={`${((metrics.classifier?.precision || 0) * 100).toFixed(1)}%`} />
            <MetricChip label="Recall" value={`${((metrics.classifier?.recall || 0) * 100).toFixed(1)}%`} />
            <MetricChip label="F1 Score" value={`${((metrics.classifier?.f1_score || 0) * 100).toFixed(1)}%`} />
            <MetricChip label="ROC-AUC" value={`${(metrics.classifier?.roc_auc || 0).toFixed(3)}`} />
            <MetricChip label="RUL MAE" value={`${metrics.regressor?.mae_days ?? '—'} days`} />
          </div>
          {Array.isArray(metrics.model_comparison) && metrics.model_comparison.length > 0 && (
            <div className="mt-4 overflow-x-auto border-t border-slate-100 pt-3">
              <div className="text-xs font-semibold text-slate-700 mb-2">
                Classifier Comparison (Leak-Free Grouped Split · Selected: {metrics.selected_classifier})
              </div>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-500 uppercase">
                  <tr>
                    <th className="px-3 py-1.5">Algorithm</th>
                    <th className="px-3 py-1.5">Accuracy</th>
                    <th className="px-3 py-1.5">Precision</th>
                    <th className="px-3 py-1.5">Recall</th>
                    <th className="px-3 py-1.5">F1-Score</th>
                    <th className="px-3 py-1.5">ROC-AUC</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {metrics.model_comparison.map((m: any) => (
                    <tr
                      key={m.algorithm}
                      className={m.algorithm === metrics.selected_classifier ? 'bg-blue-50/40 font-semibold' : ''}
                    >
                      <td className="px-3 py-1.5">
                        {m.algorithm}{' '}
                        {m.algorithm === metrics.selected_classifier && (
                          <span className="ml-1 rounded bg-blue-100 px-1.5 py-0.5 text-[10px] text-blue-700">
                            Selected
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-1.5 tabular-nums">{(m.accuracy * 100).toFixed(1)}%</td>
                      <td className="px-3 py-1.5 tabular-nums">{(m.precision * 100).toFixed(1)}%</td>
                      <td className="px-3 py-1.5 tabular-nums">{(m.recall * 100).toFixed(1)}%</td>
                      <td className="px-3 py-1.5 tabular-nums">{(m.f1_score * 100).toFixed(1)}%</td>
                      <td className="px-3 py-1.5 tabular-nums">{m.roc_auc.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Predictions List */}
      <div className="space-y-4">
        {predictions.map((p) => (
          <div key={p.asset_id} className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2.5">
                  <Link
                    to={`/assets/${p.asset_id}`}
                    className="text-base font-bold text-[#2563EB] hover:underline"
                  >
                    {p.asset_code}
                  </Link>
                  <span className="text-sm font-medium text-slate-700">{p.asset_name}</span>
                  <HealthBadge score={p.health_score} status={p.status} />
                  {p.is_stale && (
                    <span className="rounded-md bg-amber-50 border border-amber-200 px-2 py-0.5 text-[11px] font-medium text-amber-800">
                      Stale Telemetry
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {p.asset_type} · Last reading: {formatDateTime(p.last_sensor_at)}
                  {p.explanation_method ? ` · Explanation: ${p.explanation_method}` : ''}
                </p>
              </div>

              <div className="flex items-center gap-4">
                <div className="text-right">
                  <div className="text-[11px] text-slate-500">Failure Probability</div>
                  <div className="text-lg font-bold tabular-nums text-slate-900">
                    {p.failure_probability != null
                      ? `${(p.failure_probability * 100).toFixed(1)}%`
                      : 'Unavailable'}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-[11px] text-slate-500">Est. RUL</div>
                  <div className="text-lg font-bold tabular-nums text-slate-900">
                    {p.predicted_rul_days != null ? `${p.predicted_rul_days.toFixed(0)} days` : '—'}
                  </div>
                </div>
                <Link
                  to={`/predictions/${p.asset_id}`}
                  className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Details
                </Link>
                <button
                  onClick={() => handleRerun(p.asset_id)}
                  disabled={runningAssetId === p.asset_id}
                  className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 disabled:opacity-50"
                  title="Re-run ML Prediction"
                >
                  <RefreshCw
                    className={`h-4 w-4 ${runningAssetId === p.asset_id ? 'animate-spin' : ''}`}
                  />
                </button>
              </div>
            </div>

            {p.status === 'insufficient_data' ? (
              <div className="mt-3 rounded-lg bg-slate-50 border border-slate-200 p-3 text-xs text-slate-600">
                {p.status_message}
              </div>
            ) : (
              <div className="mt-4 grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="rounded-lg bg-slate-50 border border-slate-100 p-3.5">
                  <div className="text-xs font-semibold text-slate-700 mb-2">
                    Top Contributing Factors
                  </div>
                  <ul className="space-y-1.5 text-xs text-slate-600">
                    {p.contributing_factors.map((f, i) => (
                      <li key={i} className="flex items-start gap-2">
                        <span
                          className={`mt-1 h-1.5 w-1.5 rounded-full shrink-0 ${
                            f.direction === 'risk_increasing' ? 'bg-red-500' : 'bg-emerald-500'
                          }`}
                        />
                        <span>{f.description}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-lg bg-blue-50/50 border border-blue-100 p-3.5">
                  <div className="flex items-center justify-between mb-1.5">
                    <span className="text-xs font-semibold text-slate-800 flex items-center gap-1.5">
                      <Sparkles className="h-3.5 w-3.5 text-[#2563EB]" />
                      Maintenance Recommendation
                    </span>
                    <span className="text-[10px] font-medium text-blue-700 uppercase">
                      {p.recommendation_source}
                    </span>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed">{p.recommendation_text}</p>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

const MetricChip: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
    <div className="text-[11px] text-slate-500">{label}</div>
    <div className="mt-0.5 text-sm font-bold tabular-nums text-slate-900">{value}</div>
  </div>
);
