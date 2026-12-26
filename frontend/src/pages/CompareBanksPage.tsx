import React, { useEffect, useState } from "react";
import { Download, GitCompare, Plus, X } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, resolveDownloadUrl } from "../services/api";
import type { BankSummary } from "../types/finguard";
import { BandBadge, DisclaimerBanner, ErrorState, LoadingState, TrendPill } from "../components/ui";

const LINE_COLORS = ["#0F766E", "#0F172A", "#D97706", "#2563EB", "#9333EA", "#DC2626"];

export function CompareBanksPage() {
  const [allBanks, setAllBanks] = useState<BankSummary[]>([]);
  const [selected, setSelected] = useState<string[]>(["HDFC BANK LIMITED", "ICICI BANK LIMITED", "AXIS BANK LIMITED"]);
  const [addCandidate, setAddCandidate] = useState("");
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    api.listBanks().then((res) => {
      setAllBanks(res.banks);
      if (res.banks.length > 0) setAddCandidate(res.banks[0].bank_name);
    });
  }, []);

  const runCompare = async (names: string[]) => {
    if (names.length < 2) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.compareBanks(names);
      setResult(res);
    } catch (e: any) {
      setError(e?.message || "Comparison failed.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runCompare(selected);
  }, [selected]);

  const handleAdd = () => {
    if (!addCandidate || selected.includes(addCandidate) || selected.length >= 6) return;
    setSelected([...selected, addCandidate]);
  };

  const handleRemove = (name: string) => {
    if (selected.length <= 2) return;
    setSelected(selected.filter((s) => s !== name));
  };

  const handleDownloadComparison = async () => {
    setDownloading(true);
    try {
      const res = await api.generateComparisonReport(selected);
      window.open(resolveDownloadUrl(res.download_url), "_blank");
    } catch (e: any) {
      alert(e?.message || "Failed to generate comparison Excel.");
    } finally {
      setDownloading(false);
    }
  };

  // Build aligned timeline for multi-line Recharts
  const chartData = React.useMemo(() => {
    if (!result?.banks) return [];
    const fyMap: Record<string, Record<string, any>> = {};
    for (const item of result.banks) {
      const name = item.summary.bank_name;
      for (const h of item.history) {
        if (!fyMap[h.financial_year]) fyMap[h.financial_year] = { financial_year: h.financial_year };
        fyMap[h.financial_year][name] = h.fin_guard_score;
      }
    }
    return Object.values(fyMap).sort((a, b) => String(a.financial_year).localeCompare(String(b.financial_year)));
  }, [result]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Compare Banks</h1>
          <p className="text-sm text-slate-600 mt-1">
            Side-by-side comparison of FinGuard scores, ratios, historical trends, and AI annual projections.
          </p>
        </div>
        <button
          onClick={handleDownloadComparison}
          disabled={downloading || selected.length < 2}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50 self-start"
        >
          <Download className="w-3.5 h-3.5" />
          {downloading ? "Exporting..." : "Download Comparison Excel"}
        </button>
      </div>

      {/* Bank Selection Bar */}
      <div className="card-surface p-4 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          {selected.map((name) => (
            <span
              key={name}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 border border-slate-200 text-xs font-semibold text-slate-800"
            >
              {name}
              {selected.length > 2 && (
                <button
                  onClick={() => handleRemove(name)}
                  className="text-slate-400 hover:text-rose-600"
                  aria-label={`Remove ${name}`}
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </span>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={addCandidate}
            onChange={(e) => setAddCandidate(e.target.value)}
            className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white max-w-sm"
          >
            {allBanks.map((b) => (
              <option key={b.bank_name} value={b.bank_name}>
                {b.bank_name} ({b.bank_type})
              </option>
            ))}
          </select>
          <button
            onClick={handleAdd}
            disabled={selected.length >= 6}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-teal-700 text-white text-xs font-semibold hover:bg-teal-800 disabled:opacity-50"
          >
            <Plus className="w-3.5 h-3.5" /> Add Bank (max 6)
          </button>
          <div className="text-xs text-slate-500 ml-auto flex gap-2">
            <button
              onClick={() => setSelected(["STATE BANK OF INDIA", "BANK OF BARODA", "PUNJAB NATIONAL BANK"])}
              className="text-teal-700 font-medium hover:underline"
            >
              Preset: Top PSBs
            </button>
            <span>·</span>
            <button
              onClick={() => setSelected(["AU SMALL FINANCE BANK LIMITED", "EQUITAS SMALL FINANCE BANK LIMITED", "UJJIVAN SMALL FINANCE BANK LIMITED"])}
              className="text-teal-700 font-medium hover:underline"
            >
              Preset: SFB Peers
            </button>
          </div>
        </div>
      </div>

      {loading ? (
        <LoadingState message="Comparing selected banks..." />
      ) : error ? (
        <ErrorState message={error} onRetry={() => runCompare(selected)} />
      ) : (
        result && (
          <>
            {!result.peer_compatible && result.compatibility_warning && (
              <DisclaimerBanner title="Cross-Category Peer Limitation" variant="warning">
                {result.compatibility_warning}
              </DisclaimerBanner>
            )}

            {/* Comparison Table */}
            <div className="card-surface overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                  <tr>
                    <th className="py-3 px-4 font-semibold">Metric</th>
                    {result.banks.map((b: any) => (
                      <th key={b.summary.bank_name} className="py-3 px-4 font-bold text-slate-900">
                        <div>{b.summary.bank_name}</div>
                        <div className="text-[11px] font-normal text-slate-500">{b.summary.bank_type}</div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-700">FinGuard Score (Latest FY)</td>
                    {result.banks.map((b: any) => {
                      const isBest = result.highlights?.fin_guard_score?.strongest_bank === b.summary.bank_name;
                      const isWorst = result.highlights?.fin_guard_score?.weakest_bank === b.summary.bank_name;
                      return (
                        <td key={b.summary.bank_name} className="py-3 px-4">
                          <div className="flex items-center gap-2">
                            <span className={`font-bold ${isBest ? "text-emerald-700" : isWorst ? "text-rose-700" : "text-slate-900"}`}>
                              {b.summary.fin_guard_score !== null ? b.summary.fin_guard_score.toFixed(2) : "Excluded"}
                            </span>
                            <BandBadge band={b.summary.score_band} />
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-700">YoY Score Trend</td>
                    {result.banks.map((b: any) => (
                      <td key={b.summary.bank_name} className="py-3 px-4">
                        <TrendPill direction={b.summary.trend_direction} delta={b.summary.score_change} />
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-700">Net NPA Ratio (%) — Lower Better</td>
                    {result.banks.map((b: any) => (
                      <td
                        key={b.summary.bank_name}
                        className={`py-3 px-4 font-semibold ${
                          result.highlights?.net_npa_ratio?.strongest_bank === b.summary.bank_name ? "text-emerald-700" : ""
                        }`}
                      >
                        {b.summary.net_npa_ratio !== null ? `${b.summary.net_npa_ratio.toFixed(2)}%` : "N/A"}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-700">CAR (%) — Higher Better</td>
                    {result.banks.map((b: any) => (
                      <td
                        key={b.summary.bank_name}
                        className={`py-3 px-4 font-semibold ${
                          result.highlights?.car?.strongest_bank === b.summary.bank_name ? "text-emerald-700" : ""
                        }`}
                      >
                        {b.summary.car !== null ? `${b.summary.car.toFixed(2)}%` : "N/A"}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-700">ROA (%) — Higher Better</td>
                    {result.banks.map((b: any) => (
                      <td
                        key={b.summary.bank_name}
                        className={`py-3 px-4 font-semibold ${
                          result.highlights?.roa?.strongest_bank === b.summary.bank_name ? "text-emerald-700" : ""
                        }`}
                      >
                        {b.summary.roa !== null ? `${b.summary.roa.toFixed(2)}%` : "N/A"}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-700">Cost-to-Income (%) — Lower Better</td>
                    {result.banks.map((b: any) => (
                      <td key={b.summary.bank_name} className="py-3 px-4 font-semibold">
                        {b.summary.cost_to_income !== null ? `${b.summary.cost_to_income.toFixed(2)}%` : "N/A"}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-700">AI Next-Year Forecast</td>
                    {result.banks.map((b: any) => (
                      <td key={b.summary.bank_name} className="py-3 px-4">
                        {b.prediction?.eligible ? (
                          <div>
                            <span className="font-bold text-slate-900">
                              {b.prediction.predicted_next_year_score.toFixed(2)}
                            </span>{" "}
                            <span className="text-slate-500">({b.prediction.target_financial_year})</span>
                          </div>
                        ) : (
                          <span className="text-slate-400">Unavailable</span>
                        )}
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>

            {/* Historical Overlay Chart */}
            <section className="card-surface p-5">
              <div className="flex items-center gap-2 mb-1">
                <GitCompare className="w-4 h-4 text-teal-700" />
                <h2 className="text-sm font-bold text-slate-900">Historical FinGuard Score Comparison</h2>
              </div>
              <p className="text-xs text-slate-500 mb-4">Multi-year FinGuard health score comparison across aligned FYs</p>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="financial_year" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    {result.banks.map((b: any, idx: number) => (
                      <Line
                        key={b.summary.bank_name}
                        type="monotone"
                        dataKey={b.summary.bank_name}
                        stroke={LINE_COLORS[idx % LINE_COLORS.length]}
                        strokeWidth={2.2}
                        dot={false}
                        connectNulls
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
          </>
        )
      )}
    </div>
  );
}

