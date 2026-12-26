import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Award,
  Building2,
  GitCompare,
  Newspaper,
  Search,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { api } from "../services/api";
import type { BankSummary, OverviewResponse, PreferencesResponse } from "../types/finguard";
import {
  BandBadge,
  DisclaimerBanner,
  ErrorState,
  LoadingState,
  SentimentBadge,
  SeverityBadge,
} from "../components/ui";

export function HomePage() {
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [prefs, setPrefs] = useState<PreferencesResponse | null>(null);
  const [banks, setBanks] = useState<BankSummary[]>([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, pr, bk] = await Promise.all([
        api.getOverview(),
        api.getPreferences(),
        api.listBanks(),
      ]);
      setOverview(ov);
      setPrefs(pr);
      setBanks(bk.banks);
    } catch (e: any) {
      setError(e?.message || "Failed to load overview metrics.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (loading) return <LoadingState message="Loading FinGuard sector intelligence..." />;
  if (error || !overview) return <ErrorState message={error || "Overview unavailable"} onRetry={load} />;

  const matchingBanks =
    searchTerm.trim().length > 0
      ? banks.filter((b) => b.bank_name.toLowerCase().includes(searchTerm.toLowerCase())).slice(0, 6)
      : [];

  return (
    <div className="space-y-6">
      {/* Hero + Instant Search */}
      <section className="card-surface p-6 sm:p-8 bg-white">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl space-y-2.5">
            <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-semibold bg-teal-50 text-teal-800 border border-teal-200">
              AI-Powered Bank Health Intelligence
            </span>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
              Understand Indian bank financial health in plain language.
            </h1>
            <p className="text-sm text-slate-600 leading-relaxed">
              FinGuard tracks <strong className="text-slate-900">{overview.total_banks_covered} Indian banks</strong> across{" "}
              <strong className="text-slate-900">{overview.data_coverage_years}</strong> using verified Reserve Bank of India (RBI)
              disclosures across four core health ratios: Net NPA, Capital Adequacy (CAR), Return on Assets (ROA), and Cost-to-Income.
            </p>
          </div>

          <div className="w-full lg:w-96 relative">
            <label htmlFor="home-bank-search" className="block text-xs font-semibold text-slate-700 mb-1.5">
              Quick Bank Lookup
            </label>
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                id="home-bank-search"
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search HDFC, SBI, ICICI, Axis..."
                className="w-full pl-10 pr-4 py-2.5 text-sm rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-teal-600/30 focus:border-teal-600"
              />
            </div>
            {matchingBanks.length > 0 && (
              <div className="absolute left-0 right-0 mt-1.5 bg-white rounded-xl border border-slate-200 shadow-lg z-20 divide-y divide-slate-100">
                {matchingBanks.map((b) => (
                  <button
                    key={b.bank_name}
                    onClick={() => navigate(`/health/${encodeURIComponent(b.bank_name)}`)}
                    className="w-full px-4 py-2.5 text-left hover:bg-slate-50 flex items-center justify-between gap-2"
                  >
                    <div>
                      <div className="text-xs font-semibold text-slate-900">{b.bank_name}</div>
                      <div className="text-[11px] text-slate-500">{b.bank_type}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      {b.fin_guard_score !== null && (
                        <span className="text-xs font-bold text-slate-800">{b.fin_guard_score.toFixed(1)}</span>
                      )}
                      <BandBadge band={b.score_band} />
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Quick Navigation Actions */}
        <div className="mt-6 pt-5 border-t border-slate-100 flex flex-wrap gap-3">
          <button
            onClick={() => navigate("/explore")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-slate-900 text-white hover:bg-slate-800 transition"
          >
            <Building2 className="w-4 h-4" /> Explore All Banks
          </button>
          <button
            onClick={() => navigate("/compare")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-white border border-slate-200 text-slate-700 hover:bg-slate-50 transition"
          >
            <GitCompare className="w-4 h-4 text-teal-700" /> Compare Banks
          </button>
          <button
            onClick={() => navigate("/rankings")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-white border border-slate-200 text-slate-700 hover:bg-slate-50 transition"
          >
            <Award className="w-4 h-4 text-teal-700" /> View Bank Rankings
          </button>
          <button
            onClick={() => navigate("/predictions")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-white border border-slate-200 text-slate-700 hover:bg-slate-50 transition"
          >
            AI Annual Forecasts <ArrowRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </section>

      {/* Primary KPI Grid */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="card-surface p-5">
          <div className="text-xs font-medium text-slate-500">Banks Covered</div>
          <div className="mt-1.5 text-2xl font-bold text-slate-900">{overview.total_banks_covered}</div>
          <div className="mt-1 text-xs text-slate-500">
            {overview.scorable_banks_latest_fy} scored in {overview.latest_financial_year} ·{" "}
            {overview.total_historical_records.toLocaleString()} historical records
          </div>
        </div>

        <div className="card-surface p-5">
          <div className="text-xs font-medium text-slate-500">Avg. FinGuard Score ({overview.latest_financial_year})</div>
          <div className="mt-1.5 text-2xl font-bold text-slate-900">
            {overview.average_finguard_score_latest_fy.toFixed(2)} <span className="text-sm font-normal text-slate-400">/ 100</span>
          </div>
          <div className="mt-1 text-xs text-slate-500">
            Latest FY across {overview.total_scored_records} scored records overall
          </div>
        </div>

        <div className="card-surface p-5">
          <div className="text-xs font-medium text-slate-500">Score Trajectory ({overview.latest_financial_year})</div>
          <div className="mt-2 flex items-center gap-4">
            <div className="flex items-center gap-1.5 text-emerald-700 font-bold text-lg">
              <TrendingUp className="w-4 h-4" />
              {overview.improving_banks_count} <span className="text-xs font-medium">Improving</span>
            </div>
            <div className="flex items-center gap-1.5 text-rose-700 font-bold text-lg">
              <TrendingDown className="w-4 h-4" />
              {overview.deteriorating_banks_count} <span className="text-xs font-medium">Weakening</span>
            </div>
          </div>
          <div className="mt-1 text-xs text-slate-500">{overview.stable_banks_count} stable (±2 pts YoY)</div>
        </div>

        <div className="card-surface p-5">
          <div className="text-xs font-medium text-slate-500">Active Early-Warning Alerts</div>
          <div className="mt-1.5 text-2xl font-bold text-slate-900">{overview.active_alerts_count}</div>
          <div className="mt-1 text-xs text-amber-700 font-medium">
            {overview.unread_alerts_count} unread · Annual rules + verified news
          </div>
        </div>
      </section>

      {/* Recently Viewed + Alerts + News */}
      {prefs && prefs.recently_viewed.length > 0 && (
        <section className="card-surface p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-bold text-slate-900">Recently Viewed Banks</h2>
            <span className="text-xs text-slate-500">Saved locally across restarts</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {prefs.recently_viewed.map((name) => {
              const info = banks.find((b) => b.bank_name === name);
              return (
                <button
                  key={name}
                  onClick={() => navigate(`/health/${encodeURIComponent(name)}`)}
                  className="px-3 py-2 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white text-left transition flex items-center gap-2.5"
                >
                  <span className="text-xs font-semibold text-slate-800">{name}</span>
                  {info?.fin_guard_score !== null && info?.fin_guard_score !== undefined && (
                    <span className="text-xs font-bold text-teal-700">{info.fin_guard_score.toFixed(1)}</span>
                  )}
                </button>
              );
            })}
          </div>
        </section>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Top Early Warnings */}
        <section className="card-surface p-5 flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-600" />
              <h2 className="text-sm font-bold text-slate-900">Priority Early-Warning Alerts</h2>
            </div>
            <button onClick={() => navigate("/warnings")} className="text-xs font-semibold text-teal-700 hover:underline">
              View all →
            </button>
          </div>
          {overview.top_alerts.length === 0 ? (
            <div className="text-xs text-slate-500 py-6 text-center">No unread alerts remaining.</div>
          ) : (
            <div className="divide-y divide-slate-100">
              {overview.top_alerts.map((a) => (
                <button
                  key={a.id}
                  onClick={() => navigate(`/health/${encodeURIComponent(a.bank_name)}`)}
                  className="w-full py-3 text-left hover:bg-slate-50/70 transition flex items-start justify-between gap-3"
                >
                  <div>
                    <div className="text-xs font-semibold text-slate-900">{a.title}</div>
                    <div className="text-[11px] text-slate-500 mt-0.5">
                      Trigger: {a.triggering_indicator} · {a.financial_year}
                    </div>
                  </div>
                  <SeverityBadge severity={a.severity} />
                </button>
              ))}
            </div>
          )}
        </section>

        {/* Latest Verified Banking News */}
        <section className="card-surface p-5 flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Newspaper className="w-4 h-4 text-teal-700" />
              <h2 className="text-sm font-bold text-slate-900">Latest Banking News & Sentiment</h2>
            </div>
            <button onClick={() => navigate("/news")} className="text-xs font-semibold text-teal-700 hover:underline">
              News Zone →
            </button>
          </div>
          {overview.latest_news.length === 0 ? (
            <div className="py-6 text-center space-y-2">
              <p className="text-xs text-slate-500">
                No cached news articles yet. Open News & Sentiment to fetch live verified RBI and banking RSS feeds.
              </p>
              <button
                onClick={() => navigate("/news")}
                className="px-3 py-1.5 rounded-lg bg-teal-700 text-white text-xs font-semibold hover:bg-teal-800"
              >
                Open News & Sentiment
              </button>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {overview.latest_news.map((n) => (
                <a
                  key={n.id}
                  href={n.article_url}
                  target="_blank"
                  rel="noreferrer"
                  className="block py-3 hover:bg-slate-50/70 transition"
                >
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-[11px] font-medium text-slate-500">
                      {n.source} · {n.published_at}
                    </span>
                    <SentimentBadge sentiment={n.sentiment} />
                  </div>
                  <div className="text-xs font-semibold text-slate-900 line-clamp-2">{n.headline}</div>
                </a>
              ))}
            </div>
          )}
        </section>
      </div>

      <DisclaimerBanner title="Regulatory & Data Scope Disclaimer">
        FinGuard bands (Safe 80–100, Caution 60–79, At-Risk 40–59, Critical 0–39) are project-defined peer benchmarks,
        not official RBI supervisory ratings. Because supplied financial datasets contain annual FY data only,
        financial forecasts are annual (next FY) rather than fabricated quarterly estimates.
      </DisclaimerBanner>
    </div>
  );
}

