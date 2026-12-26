import React, { useEffect, useState } from "react";
import { BrainCircuit, CheckCircle2 } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";
import type { BankSummary, PredictionResponse } from "../types/finguard";
import { BandBadge, DisclaimerBanner, ErrorState, LoadingState } from "../components/ui";

export function AiPredictionsPage() {
  const [banks, setBanks] = useState<BankSummary[]>([]);
  const [selectedBank, setSelectedBank] = useState("HDFC BANK LIMITED");
  const [pred, setPred] = useState<PredictionResponse | null>(null);
  const [mlOverview, setMlOverview] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.listBanks(), api.getMlOverview()])
      .then(([bk, ml]) => {
        setBanks(bk.banks);
        setMlOverview(ml);
      })
      .catch((e: any) => setError(e?.message || "Failed to load ML metadata."));
  }, []);

  useEffect(() => {
    setLoading(true);
    setError(null);
    api
      .getPrediction(selectedBank)
      .then((res) => setPred(res))
      .catch((e: any) => setError(e?.message || "Prediction failed."))
      .finally(() => setLoading(false));
  }, [selectedBank]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">AI Next-Year Health Prediction</h1>
          <p className="text-sm text-slate-600 mt-1">
            Chronologically validated ML forecast of next financial year's FinGuard composite score with SHAP explainability.
          </p>
        </div>

        <select
          value={selectedBank}
          onChange={(e) => setSelectedBank(e.target.value)}
          className="px-3.5 py-2 text-sm rounded-lg border border-slate-300 bg-white font-medium text-slate-800 max-w-sm"
        >
          {banks.map((b) => (
            <option key={b.bank_name} value={b.bank_name}>
              {b.bank_name} ({b.bank_type})
            </option>
          ))}
        </select>
      </div>

      <DisclaimerBanner title="Annual Scope & Meaning of Prediction" variant="warning">
        Predictions estimate next financial year's <strong>FinGuard project health score</strong> — NOT bank failure or
        regulatory default. Because supplied datasets are strictly annual, forecasts represent 1-year-ahead annual FY targets.
      </DisclaimerBanner>

      {loading ? (
        <LoadingState message={`Running chronological ML forecast for ${selectedBank}...`} />
      ) : error || !pred ? (
        <ErrorState message={error || "Prediction unavailable"} />
      ) : !pred.eligible ? (
        <div className="card-surface p-6 border-amber-200 bg-amber-50/50 space-y-2">
          <h2 className="text-base font-bold text-amber-950">Prediction Unavailable for {pred.bank_name}</h2>
          <p className="text-sm text-amber-900">{pred.reason}</p>
          <p className="text-xs text-amber-800">{pred.disclaimer}</p>
        </div>
      ) : (
        <>
          <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="card-surface p-5">
              <div className="text-xs text-slate-500">Current Score ({pred.base_financial_year})</div>
              <div className="mt-1.5 text-2xl font-bold text-slate-900">{pred.current_score?.toFixed(2)}</div>
              <div className="mt-2">
                <BandBadge band={pred.current_band} />
              </div>
            </div>

            <div className="card-surface p-5">
              <div className="text-xs text-slate-500">Predicted Score ({pred.target_financial_year})</div>
              <div className="mt-1.5 text-2xl font-bold text-teal-800">
                {pred.predicted_next_year_score?.toFixed(2)}
              </div>
              <div className="mt-2">
                <BandBadge band={pred.predicted_band} />
              </div>
            </div>

            <div className="card-surface p-5">
              <div className="text-xs text-slate-500">Expected Annual Change</div>
              <div
                className={`mt-1.5 text-2xl font-bold ${
                  (pred.expected_score_change ?? 0) >= 0 ? "text-emerald-700" : "text-rose-700"
                }`}
              >
                {(pred.expected_score_change ?? 0) >= 0 ? "+" : ""}
                {pred.expected_score_change?.toFixed(2)} pts
              </div>
              <div className="mt-1 text-xs font-medium text-slate-600">{pred.forecast_horizon}</div>
            </div>

            <div className="card-surface p-5">
              <div className="text-xs text-slate-500">Projected Trajectory Status</div>
              <div className="mt-1.5 text-2xl font-bold text-slate-900">{pred.trajectory_status}</div>
              <div className="mt-1 text-xs text-slate-500">{pred.model_summary.model_name}</div>
            </div>
          </section>

          {/* Local SHAP Drivers */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="card-surface p-5">
              <div className="flex items-center gap-2 mb-1">
                <BrainCircuit className="w-4 h-4 text-teal-700" />
                <h2 className="text-sm font-bold text-slate-900">Top Local Prediction Drivers (SHAP)</h2>
              </div>
              <p className="text-xs text-slate-500 mb-4">
                How each input feature pushes the predicted score change up or down relative to training expectations.
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={pred.top_factors || []}
                    layout="vertical"
                    margin={{ left: 20, right: 20 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="label" width={170} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="impact_points" name="SHAP Impact (pts)">
                      {(pred.top_factors || []).map((entry, idx) => (
                        <Cell key={idx} fill={entry.impact_points >= 0 ? "#059669" : "#DC2626"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="card-surface p-5 space-y-3">
              <h2 className="text-sm font-bold text-slate-900">Limitations & Prediction Context</h2>
              <ul className="space-y-2 text-xs text-slate-700 list-disc pl-4">
                {(pred.limitations || []).map((lim, i) => (
                  <li key={i}>{lim}</li>
                ))}
              </ul>
              {mlOverview?.global_feature_importance && (
                <div className="pt-3 border-t border-slate-100">
                  <div className="text-xs font-semibold text-slate-800 mb-2">
                    Global Chronological Test Drivers (Top Permutation Importance)
                  </div>
                  <div className="space-y-1.5">
                    {mlOverview.global_feature_importance.slice(0, 4).map((g: any) => (
                      <div key={g.feature} className="flex items-center justify-between text-xs text-slate-600">
                        <span>{g.label}</span>
                        <span className="font-semibold text-slate-900">+{g.importance_mae_drop.toFixed(3)} MAE</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>
          </div>
        </>
      )}

      {/* Chronological Model Evaluation Benchmark */}
      {mlOverview?.ml_evaluation && (
        <section className="card-surface p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Chronological Model Validation vs. Persistence Baseline
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">{mlOverview.ml_evaluation.split_strategy}</p>
            </div>
            {mlOverview.ml_evaluation.model_beats_baseline && (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5" /> Selected Model Outperforms Persistence Baseline
              </span>
            )}
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 text-slate-600 border-y border-slate-200">
                <tr>
                  <th className="py-2.5 px-3 font-semibold">Candidate Model</th>
                  <th className="py-2.5 px-3 font-semibold">MAE</th>
                  <th className="py-2.5 px-3 font-semibold">RMSE</th>
                  <th className="py-2.5 px-3 font-semibold">R²</th>
                  <th className="py-2.5 px-3 font-semibold">Beats Baseline?</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                <tr className="bg-slate-50/60 font-medium text-slate-700">
                  <td className="py-2.5 px-3">Persistence Baseline (Next = Current Score)</td>
                  <td className="py-2.5 px-3">
                    {mlOverview.ml_evaluation.selected_model_evaluation.baseline_metrics.mae.toFixed(4)}
                  </td>
                  <td className="py-2.5 px-3">
                    {mlOverview.ml_evaluation.selected_model_evaluation.baseline_metrics.rmse.toFixed(4)}
                  </td>
                  <td className="py-2.5 px-3">
                    {mlOverview.ml_evaluation.selected_model_evaluation.baseline_metrics.r2.toFixed(4)}
                  </td>
                  <td className="py-2.5 px-3">Reference Benchmark</td>
                </tr>
                {mlOverview.ml_evaluation.all_models_ranked.map((m: any) => (
                  <tr
                    key={m.model_name}
                    className={
                      m.model_name === mlOverview.ml_evaluation.selected_model
                        ? "bg-teal-50/50 font-semibold text-slate-900"
                        : "text-slate-700"
                    }
                  >
                    <td className="py-2.5 px-3">{m.model_name}</td>
                    <td className="py-2.5 px-3">{m.test_metrics.mae.toFixed(4)}</td>
                    <td className="py-2.5 px-3">{m.test_metrics.rmse.toFixed(4)}</td>
                    <td className="py-2.5 px-3">{m.test_metrics.r2.toFixed(4)}</td>
                    <td className="py-2.5 px-3">
                      {m.passes_all_baseline_checks ? (
                        <span className="text-emerald-700 font-semibold">Yes (All 3 metrics)</span>
                      ) : (
                        <span className="text-slate-500">No</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

