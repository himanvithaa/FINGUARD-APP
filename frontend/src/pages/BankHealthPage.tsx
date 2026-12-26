import React, { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  Bookmark,
  Download,
  FlaskConical,
  Info,
  RotateCcw,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, resolveDownloadUrl } from "../services/api";
import type { BankProfileResponse, BankSummary, SimulationResponse } from "../types/finguard";
import { BandBadge, DisclaimerBanner, ErrorState, LoadingState, TrendPill } from "../components/ui";

export function BankHealthPage() {
  const { bankName } = useParams<{ bankName?: string }>();
  const navigate = useNavigate();

  const [allBanks, setAllBanks] = useState<BankSummary[]>([]);
  const [selectedBank, setSelectedBank] = useState<string>(
    bankName ? decodeURIComponent(bankName) : "HDFC BANK LIMITED"
  );
  const [profile, setProfile] = useState<BankProfileResponse | null>(null);
  const [isSaved, setIsSaved] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [ratioChartMetric, setRatioChartMetric] = useState<"net_npa_ratio" | "car" | "roa" | "cost_to_income">("net_npa_ratio");

  // What-If Simulator inputs
  const [simNpa, setSimNpa] = useState<number>(1.0);
  const [simCar, setSimCar] = useState<number>(15.0);
  const [simRoa, setSimRoa] = useState<number>(1.0);
  const [simCi, setSimCi] = useState<number>(48.0);
  const [simResult, setSimResult] = useState<SimulationResponse | null>(null);
  const [simError, setSimError] = useState<string | null>(null);

  const [downloadingFmt, setDownloadingFmt] = useState<"pdf" | "xlsx" | null>(null);

  useEffect(() => {
    if (bankName) setSelectedBank(decodeURIComponent(bankName));
  }, [bankName]);

  useEffect(() => {
    api.listBanks().then((res) => setAllBanks(res.banks)).catch(() => {});
  }, []);

  const loadProfile = async (name: string) => {
    setLoading(true);
    setError(null);
    setSimResult(null);
    setSimError(null);
    try {
      const [prof, prefs] = await Promise.all([
        api.getBankProfile(name),
        api.getPreferences(),
      ]);
      setProfile(prof);
      setIsSaved(prefs.saved_banks.includes(name));
      api.recordRecentBank(name).catch(() => {});

      const s = prof.summary;
      setSimNpa(s.net_npa_ratio ?? 1.0);
      setSimCar(s.car ?? 15.0);
      setSimRoa(s.roa ?? 1.0);
      setSimCi(s.cost_to_income ?? 48.0);
    } catch (e: any) {
      setError(e?.message || "Could not load bank profile.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProfile(selectedBank);
  }, [selectedBank]);

  const handleToggleSave = async () => {
    if (!profile) return;
    if (isSaved) {
      await api.unsaveBank(profile.summary.bank_name);
      setIsSaved(false);
    } else {
      await api.saveBank(profile.summary.bank_name);
      setIsSaved(true);
    }
  };

  const handleDownload = async (format: "pdf" | "xlsx") => {
    if (!profile) return;
    setDownloadingFmt(format);
    try {
      const res = await api.generateReport({
        bank_name: profile.summary.bank_name,
        financial_year: profile.summary.latest_financial_year,
        historical_period: "all",
        report_format: format,
      });
      window.open(resolveDownloadUrl(res.download_url), "_blank");
    } catch (e: any) {
      alert(e?.message || "Failed to generate report.");
    } finally {
      setDownloadingFmt(null);
    }
  };

  const runSimulation = async () => {
    if (!profile) return;
    setSimError(null);
    try {
      const res = await api.simulate({
        bank_name: profile.summary.bank_name,
        net_npa_ratio: simNpa,
        car: simCar,
        roa: simRoa,
        cost_to_income: simCi,
      });
      setSimResult(res);
    } catch (e: any) {
      setSimError(e?.message || "Simulation failed.");
    }
  };

  const resetSim = () => {
    if (!profile) return;
    const s = profile.summary;
    setSimNpa(s.net_npa_ratio ?? 1.0);
    setSimCar(s.car ?? 15.0);
    setSimRoa(s.roa ?? 1.0);
    setSimCi(s.cost_to_income ?? 48.0);
    setSimResult(null);
    setSimError(null);
  };

  if (loading) return <LoadingState message={`Loading health profile for ${selectedBank}...`} />;
  if (error || !profile) return <ErrorState message={error || "Bank unavailable"} onRetry={() => loadProfile(selectedBank)} />;

  const { summary, history, health_explanation, prediction, indicator_glossary } = profile;

  const metricCards = [
    { key: "Net_NPA_Ratio", val: summary.net_npa_ratio, unit: "%" },
    { key: "CAR", val: summary.car, unit: "%" },
    { key: "ROA", val: summary.roa, unit: "%" },
    { key: "Cost_to_Income", val: summary.cost_to_income, unit: "%" },
  ];

  return (
    <div className="space-y-6">
      {/* Bank Selector + Action Header */}
      <div className="card-surface p-6">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl sm:text-2xl font-bold text-slate-900">{summary.bank_name}</h1>
              <BandBadge band={summary.score_band} />
            </div>
            <div className="text-xs text-slate-500">
              {summary.bank_type} · Latest FY: {summary.latest_financial_year} ·{" "}
              {summary.available_years_count} years on record
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {allBanks.length > 0 && (
              <select
                value={selectedBank}
                onChange={(e) => navigate(`/health/${encodeURIComponent(e.target.value)}`)}
                className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white font-medium text-slate-700 max-w-xs"
              >
                {allBanks.map((b) => (
                  <option key={b.bank_name} value={b.bank_name}>
                    {b.bank_name}
                  </option>
                ))}
              </select>
            )}

            <button
              onClick={handleToggleSave}
              className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border transition ${
                isSaved
                  ? "bg-teal-50 border-teal-300 text-teal-800"
                  : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50"
              }`}
            >
              <Bookmark className="w-3.5 h-3.5" />
              {isSaved ? "Saved" : "Save"}
            </button>

            <button
              onClick={() => handleDownload("pdf")}
              disabled={downloadingFmt !== null}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Download className="w-3.5 h-3.5" />
              {downloadingFmt === "pdf" ? "Generating..." : "PDF Report"}
            </button>

            <button
              onClick={() => handleDownload("xlsx")}
              disabled={downloadingFmt !== null}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-white border border-slate-200 text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Download className="w-3.5 h-3.5" />
              {downloadingFmt === "xlsx" ? "Generating..." : "Excel"}
            </button>
          </div>
        </div>

        {/* Score Overview Row */}
        <div className="mt-6 pt-5 border-t border-slate-100 grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <div className="text-xs text-slate-500">Latest FinGuard Health Score</div>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-3xl font-extrabold text-slate-900">
                {summary.fin_guard_score !== null ? summary.fin_guard_score.toFixed(2) : "Excluded"}
              </span>
              {summary.fin_guard_score !== null && <span className="text-xs text-slate-400">/ 100</span>}
            </div>
            {summary.exclusion_reason && (
              <div className="text-xs text-amber-700 mt-1">{summary.exclusion_reason}</div>
            )}
          </div>

          <div>
            <div className="text-xs text-slate-500">Year-over-Year Movement</div>
            <div className="mt-2">
              <TrendPill direction={summary.trend_direction} delta={summary.score_change} />
            </div>
            {summary.previous_score !== null && (
              <div className="text-xs text-slate-500 mt-1">Prior scored FY: {summary.previous_score.toFixed(2)}</div>
            )}
          </div>

          <div>
            <div className="text-xs text-slate-500">AI Next-Year Projection ({prediction.target_financial_year || "Annual"})</div>
            {prediction.eligible ? (
              <div className="mt-1 flex items-center gap-2">
                <span className="text-xl font-bold text-slate-900">
                  {prediction.predicted_next_year_score?.toFixed(2)}
                </span>
                <BandBadge band={prediction.predicted_band} />
                <span className="text-xs font-medium text-slate-600">
                  ({(prediction.expected_score_change ?? 0) >= 0 ? "+" : ""}
                  {prediction.expected_score_change?.toFixed(2)})
                </span>
              </div>
            ) : (
              <div className="mt-1 text-xs text-slate-500">{prediction.reason}</div>
            )}
          </div>
        </div>
      </div>

      {profile.category_reclassification_note && (
        <DisclaimerBanner title="Category Transition Note" variant="warning">
          {profile.category_reclassification_note}
        </DisclaimerBanner>
      )}

      {/* 4 Core Financial Indicators + Plain-Language Guides */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {metricCards.map((m) => {
          const info = indicator_glossary[m.key];
          return (
            <div key={m.key} className="card-surface p-5 flex flex-col justify-between gap-3">
              <div>
                <div className="flex items-center justify-between text-xs text-slate-500">
                  <span className="font-semibold text-slate-700">{info.name}</span>
                  <span>Wt {info.weight}</span>
                </div>
                <div className="mt-2 text-2xl font-bold text-slate-900">
                  {m.val !== null ? `${m.val.toFixed(2)}${m.unit}` : "Not Reported"}
                </div>
                <div className="text-[11px] font-medium text-teal-700 mt-0.5">{info.direction}</div>
              </div>
              <p className="text-[11px] text-slate-600 leading-relaxed border-t border-slate-100 pt-2.5">
                {info.plain_english}
              </p>
            </div>
          );
        })}
      </section>

      {/* Historical Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="card-surface p-5">
          <h2 className="text-sm font-bold text-slate-900 mb-1">Historical FinGuard Health Score</h2>
          <p className="text-xs text-slate-500 mb-4">Annual comparable score trajectory (0–100)</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history.filter((h) => h.fin_guard_score !== null)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="financial_year" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="fin_guard_score"
                  name="FinGuard Score"
                  stroke="#0F766E"
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="card-surface p-5">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h2 className="text-sm font-bold text-slate-900">Historical Ratio Trend</h2>
              <p className="text-xs text-slate-500">Select indicator to inspect across FYs</p>
            </div>
            <select
              value={ratioChartMetric}
              onChange={(e) => setRatioChartMetric(e.target.value as any)}
              className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 bg-white font-medium"
            >
              <option value="net_npa_ratio">Net NPA Ratio (%)</option>
              <option value="car">CAR (%)</option>
              <option value="roa">ROA (%)</option>
              <option value="cost_to_income">Cost-to-Income (%)</option>
            </select>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="financial_year" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey={ratioChartMetric}
                  stroke="#0F172A"
                  strokeWidth={2.2}
                  dot={{ r: 3 }}
                  connectNulls={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      {/* Health Explanation */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Info className="w-4 h-4 text-teal-700" />
          <h2 className="text-base font-bold text-slate-900">Why Health Changed & What to Monitor</h2>
        </div>

        <p className="text-sm text-slate-700 leading-relaxed">{health_explanation.why_score_changed}</p>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4">
            <div className="flex items-center gap-2 text-xs font-bold text-emerald-800 mb-2">
              <TrendingUp className="w-4 h-4" /> Improving Drivers (YoY)
            </div>
            {health_explanation.improving_factors.length === 0 ? (
              <p className="text-xs text-slate-600">No material single-year ratio improvements recorded.</p>
            ) : (
              <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
                {health_explanation.improving_factors.map((f, idx) => (
                  <li key={idx}>{f}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-xl border border-rose-200 bg-rose-50/40 p-4">
            <div className="flex items-center gap-2 text-xs font-bold text-rose-800 mb-2">
              <TrendingDown className="w-4 h-4" /> Deteriorating Drivers (YoY)
            </div>
            {health_explanation.deteriorating_factors.length === 0 ? (
              <p className="text-xs text-slate-600">No material single-year ratio deterioration flagged.</p>
            ) : (
              <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-4">
                {health_explanation.deteriorating_factors.map((f, idx) => (
                  <li key={idx}>{f}</li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
          {health_explanation.highest_risk_indicator && (
            <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-xs font-semibold text-slate-800">
                Primary Risk Drag: {health_explanation.highest_risk_indicator.indicator}
              </div>
              <div className="text-xs text-slate-600 mt-1">{health_explanation.highest_risk_indicator.note}</div>
            </div>
          )}
          <div className="p-3.5 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-xs font-semibold text-slate-800">What to Monitor Next</div>
            <ul className="mt-1 space-y-1 text-xs text-slate-600 list-disc pl-4">
              {health_explanation.what_to_monitor_next.map((m, idx) => (
                <li key={idx}>{m}</li>
              ))}
            </ul>
          </div>
        </div>

        <div className="text-[11px] text-slate-500">{health_explanation.causation_disclaimer}</div>
      </section>

      {/* What-If Simulator */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <FlaskConical className="w-4 h-4 text-teal-700" />
              <h2 className="text-base font-bold text-slate-900">What-If Financial Simulator (Hypothetical)</h2>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Test hypothetical changes using FinGuard's exact category scoring engine. Simulated numbers are never saved.
            </p>
          </div>
          <button
            onClick={resetSim}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border border-slate-200 text-slate-600 hover:bg-slate-50"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset to Actuals
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">Net NPA Ratio (%) — Lower Better</span>
            <input
              type="number"
              step="0.1"
              value={simNpa}
              onChange={(e) => setSimNpa(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </label>
          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">CAR (%) — Higher Better</span>
            <input
              type="number"
              step="0.2"
              value={simCar}
              onChange={(e) => setSimCar(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </label>
          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">ROA (%) — Higher Better</span>
            <input
              type="number"
              step="0.1"
              value={simRoa}
              onChange={(e) => setSimRoa(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </label>
          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">Cost-to-Income (%) — Lower Better</span>
            <input
              type="number"
              step="0.5"
              value={simCi}
              onChange={(e) => setSimCi(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm"
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4">
          <button
            onClick={runSimulation}
            className="px-4 py-2 rounded-lg bg-teal-700 text-white text-xs font-semibold hover:bg-teal-800 transition"
          >
            Recalculate Hypothetical Score
          </button>

          {simError && <div className="text-xs text-rose-700 font-medium">{simError}</div>}

          {simResult && (
            <div className="flex flex-wrap items-center gap-4 bg-slate-50 border border-slate-200 rounded-xl px-4 py-2.5">
              <div>
                <div className="text-[10px] uppercase tracking-wider font-bold text-amber-700">
                  Hypothetical Simulation
                </div>
                <div className="text-xs text-slate-600">
                  Original: <strong>{simResult.original_score?.toFixed(2) ?? "N/A"}</strong>
                </div>
              </div>
              <div className="text-lg font-extrabold text-slate-900">
                → {simResult.simulated_score.toFixed(2)}
              </div>
              <BandBadge band={simResult.simulated_band} />
              {simResult.score_difference !== null && (
                <span
                  className={`text-xs font-bold ${
                    simResult.score_difference >= 0 ? "text-emerald-700" : "text-rose-700"
                  }`}
                >
                  ({simResult.score_difference >= 0 ? "+" : ""}
                  {simResult.score_difference.toFixed(2)} pts)
                </span>
              )}
            </div>
          )}
        </div>
      </section>

      <DisclaimerBanner>{profile.methodology_note}</DisclaimerBanner>
    </div>
  );
}

