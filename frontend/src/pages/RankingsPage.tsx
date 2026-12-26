import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowDownRight, ArrowUpRight, Award, Minus } from "lucide-react";
import { api } from "../services/api";
import { BandBadge, DisclaimerBanner, ErrorState, LoadingState } from "../components/ui";

export function RankingsPage() {
  const [fy, setFy] = useState("");
  const [bankType, setBankType] = useState("Private Sector Bank");
  const [sortBy, setSortBy] = useState("FinGuard_Score");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const loadRankings = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getRankings({
        financial_year: fy || undefined,
        bank_type: bankType,
        sort_by: sortBy,
      });
      setData(res);
      if (!fy) setFy(res.financial_year);
    } catch (e: any) {
      setError(e?.message || "Failed to load rankings.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRankings();
  }, [fy, bankType, sortBy]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Bank Health Rankings</h1>
        <p className="text-sm text-slate-600 mt-1">
          Category-separated peer rankings with year-over-year rank movement. Missing scores are never treated as zero.
        </p>
      </div>

      {/* Filter Bar */}
      <div className="card-surface p-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <select
          value={bankType}
          onChange={(e) => setBankType(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white font-medium"
        >
          <option value="Private Sector Bank">Private Sector Banks (Peer Group)</option>
          <option value="Public Sector Bank">Public Sector Banks (Peer Group)</option>
          <option value="Small Finance Bank">Small Finance Banks (Separate Peer Group)</option>
          <option value="Public + Private (Comparable Core Lending)">Public + Private Combined View (Excludes SFB)</option>
        </select>

        <select
          value={fy}
          onChange={(e) => setFy(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white font-medium"
        >
          {data?.available_years &&
            [...data.available_years].reverse().map((y: string) => (
              <option key={y} value={y}>
                Financial Year: {y}
              </option>
            ))}
        </select>

        <select
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white font-medium"
        >
          <option value="FinGuard_Score">Rank by: FinGuard Score (Highest First)</option>
          <option value="Net_NPA_Ratio">Rank by: Net NPA Ratio (Lowest First)</option>
          <option value="CAR">Rank by: CAR (Highest First)</option>
          <option value="ROA">Rank by: ROA (Highest First)</option>
          <option value="Cost_to_Income">Rank by: Cost-to-Income (Lowest First)</option>
        </select>
      </div>

      {data && <DisclaimerBanner variant="warning">{data.limitation_note}</DisclaimerBanner>}

      {loading ? (
        <LoadingState message="Computing comparable peer rankings..." />
      ) : error || !data ? (
        <ErrorState message={error || "Rankings unavailable"} onRetry={loadRankings} />
      ) : (
        <>
          {/* Highest, Lowest & Summary Highlights */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.highest_in_view && (
              <div className="card-surface p-5 border-emerald-200/80">
                <div className="text-xs font-semibold text-emerald-700 uppercase tracking-wide">
                  #1 Leader in Selected View ({data.financial_year})
                </div>
                <div className="mt-1.5 flex items-center justify-between">
                  <button
                    onClick={() => navigate(`/health/${encodeURIComponent(data.highest_in_view.bank_name)}`)}
                    className="text-base font-bold text-slate-900 hover:underline text-left"
                  >
                    {data.highest_in_view.bank_name}
                  </button>
                  <BandBadge band={data.highest_in_view.score_band} />
                </div>
                <div className="text-xs text-slate-600 mt-1">
                  Score: <strong>{data.highest_in_view.fin_guard_score.toFixed(2)}</strong> · Net NPA{" "}
                  {data.highest_in_view.net_npa_ratio.toFixed(2)}% · CAR {data.highest_in_view.car.toFixed(2)}%
                </div>
              </div>
            )}

            {data.lowest_in_view && (
              <div className="card-surface p-5 border-amber-200/80">
                <div className="text-xs font-semibold text-amber-700 uppercase tracking-wide">
                  Bottom Ranked in Selected View ({data.financial_year})
                </div>
                <div className="mt-1.5 flex items-center justify-between">
                  <button
                    onClick={() => navigate(`/health/${encodeURIComponent(data.lowest_in_view.bank_name)}`)}
                    className="text-base font-bold text-slate-900 hover:underline text-left"
                  >
                    {data.lowest_in_view.bank_name}
                  </button>
                  <BandBadge band={data.lowest_in_view.score_band} />
                </div>
                <div className="text-xs text-slate-600 mt-1">
                  Score: <strong>{data.lowest_in_view.fin_guard_score.toFixed(2)}</strong> · Net NPA{" "}
                  {data.lowest_in_view.net_npa_ratio.toFixed(2)}% · CAR {data.lowest_in_view.car.toFixed(2)}%
                </div>
              </div>
            )}
          </div>

          {/* Main Ranking Table */}
          <div className="card-surface overflow-x-auto">
            <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Award className="w-4 h-4 text-teal-700" />
                Rankings for FY {data.financial_year} ({data.total_ranked} comparable banks)
              </div>
              <span className="text-xs text-slate-500">Compared against FY {data.previous_financial_year}</span>
            </div>

            <table className="w-full text-xs text-left">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
                <tr>
                  <th className="py-3 px-4 font-semibold">Rank</th>
                  <th className="py-3 px-4 font-semibold">Bank Name</th>
                  <th className="py-3 px-4 font-semibold">FinGuard Score</th>
                  <th className="py-3 px-4 font-semibold">Band</th>
                  <th className="py-3 px-4 font-semibold">Prev Rank</th>
                  <th className="py-3 px-4 font-semibold">Movement</th>
                  <th className="py-3 px-4 font-semibold">Net NPA</th>
                  <th className="py-3 px-4 font-semibold">CAR</th>
                  <th className="py-3 px-4 font-semibold">ROA</th>
                  <th className="py-3 px-4 font-semibold">Cost/Inc</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.rankings.map((r: any) => (
                  <tr
                    key={r.bank_name}
                    onClick={() => navigate(`/health/${encodeURIComponent(r.bank_name)}`)}
                    className="hover:bg-slate-50 cursor-pointer"
                  >
                    <td className="py-3 px-4 font-bold text-slate-900">#{r.rank}</td>
                    <td className="py-3 px-4">
                      <div className="font-semibold text-slate-900">{r.bank_name}</div>
                      <div className="text-[11px] text-slate-500">{r.bank_type}</div>
                    </td>
                    <td className="py-3 px-4 font-bold text-slate-900">{r.fin_guard_score.toFixed(2)}</td>
                    <td className="py-3 px-4">
                      <BandBadge band={r.score_band} />
                    </td>
                    <td className="py-3 px-4 text-slate-600">{r.previous_rank ? `#${r.previous_rank}` : "—"}</td>
                    <td className="py-3 px-4">
                      {r.rank_movement === null ? (
                        <span className="text-slate-400">New</span>
                      ) : r.rank_movement > 0 ? (
                        <span className="inline-flex items-center gap-0.5 text-emerald-700 font-semibold">
                          <ArrowUpRight className="w-3.5 h-3.5" /> +{r.rank_movement}
                        </span>
                      ) : r.rank_movement < 0 ? (
                        <span className="inline-flex items-center gap-0.5 text-rose-700 font-semibold">
                          <ArrowDownRight className="w-3.5 h-3.5" /> {r.rank_movement}
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-0.5 text-slate-500">
                          <Minus className="w-3 h-3" /> 0
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4">{r.net_npa_ratio.toFixed(2)}%</td>
                    <td className="py-3 px-4">{r.car.toFixed(2)}%</td>
                    <td className="py-3 px-4">{r.roa.toFixed(2)}%</td>
                    <td className="py-3 px-4">{r.cost_to_income.toFixed(2)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Top 10 & Monitoring Lists */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="card-surface p-5">
              <h2 className="text-sm font-bold text-slate-900 mb-3">
                Top 10 Scheduled Commercial Banks (Public + Private, FY {data.financial_year})
              </h2>
              <div className="divide-y divide-slate-100">
                {data.top_10_scheduled_commercial.map((b: any, i: number) => (
                  <div key={b.bank_name} className="py-2 flex items-center justify-between text-xs">
                    <button
                      onClick={() => navigate(`/health/${encodeURIComponent(b.bank_name)}`)}
                      className="font-semibold text-slate-800 hover:underline text-left"
                    >
                      {i + 1}. {b.bank_name} <span className="font-normal text-slate-400">({b.bank_type})</span>
                    </button>
                    <div className="flex items-center gap-2">
                      <span className="font-bold">{b.fin_guard_score.toFixed(2)}</span>
                      <BandBadge band={b.score_band} />
                    </div>
                  </div>
                ))}
              </div>
            </section>

            <section className="card-surface p-5 space-y-4">
              <div>
                <h2 className="text-sm font-bold text-slate-900 mb-2">
                  Banks Requiring Closer Monitoring (At-Risk / Critical, FY {data.financial_year})
                </h2>
                {data.monitoring_required.length === 0 ? (
                  <p className="text-xs text-slate-500">No scored banks fell into At-Risk or Critical bands in {data.financial_year}.</p>
                ) : (
                  <div className="divide-y divide-slate-100">
                    {data.monitoring_required.map((b: any) => (
                      <div key={b.bank_name} className="py-2 flex items-center justify-between text-xs">
                        <button
                          onClick={() => navigate(`/health/${encodeURIComponent(b.bank_name)}`)}
                          className="font-semibold text-slate-800 hover:underline text-left"
                        >
                          {b.bank_name}
                        </button>
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-rose-700">{b.fin_guard_score.toFixed(2)}</span>
                          <BandBadge band={b.score_band} />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {data.excluded_banks_count > 0 && (
                <div className="pt-3 border-t border-slate-100">
                  <div className="text-xs font-semibold text-slate-700 mb-1">
                    Excluded from FY {data.financial_year} Rankings ({data.excluded_banks_count})
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Banks missing required ratios or Payments Banks (no lending NPA comparability) are transparently omitted
                    rather than scored zero:{" "}
                    {data.excluded_banks.map((e: any) => e.bank_name).join(", ")}.
                  </p>
                </div>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}

