import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Search } from "lucide-react";
import { api } from "../services/api";
import type { BankSummary } from "../types/finguard";
import { BandBadge, DisclaimerBanner, ErrorState, LoadingState, TrendPill } from "../components/ui";

export function ExploreBanksPage() {
  const [search, setSearch] = useState("");
  const [bankType, setBankType] = useState("All");
  const [healthCat, setHealthCat] = useState("All");
  const [fy, setFy] = useState("");
  const [sortBy, setSortBy] = useState("fin_guard_score");
  const [sortOrder, setSortOrder] = useState("desc");

  const [banks, setBanks] = useState<BankSummary[]>([]);
  const [years, setYears] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const loadBanks = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listBanks({
        search: search || undefined,
        bank_type: bankType !== "All" ? bankType : undefined,
        health_category: healthCat !== "All" ? healthCat : undefined,
        financial_year: fy || undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
      });
      setBanks(res.banks);
      if (years.length === 0) setYears(res.financial_years);
    } catch (e: any) {
      setError(e?.message || "Failed to load banks.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const id = setTimeout(loadBanks, 180);
    return () => clearTimeout(id);
  }, [search, bankType, healthCat, fy, sortBy, sortOrder]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Explore Indian Banks</h1>
        <p className="text-sm text-slate-600 mt-1">
          Search, filter by bank category and FinGuard band, and open any bank's full health profile.
        </p>
      </div>

      {/* Filters */}
      <div className="card-surface p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="relative lg:col-span-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search bank name..."
            className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-200 focus:outline-none focus:border-teal-600"
          />
        </div>

        <select
          value={bankType}
          onChange={(e) => setBankType(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white focus:outline-none focus:border-teal-600"
        >
          <option value="All">All Bank Categories</option>
          <option value="Public Sector Bank">Public Sector Banks</option>
          <option value="Private Sector Bank">Private Sector Banks</option>
          <option value="Small Finance Bank">Small Finance Banks</option>
          <option value="Payments Bank">Payments Banks (Unscored)</option>
        </select>

        <select
          value={healthCat}
          onChange={(e) => setHealthCat(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white focus:outline-none focus:border-teal-600"
        >
          <option value="All">All Health Bands</option>
          <option value="Safe">Safe (80–100)</option>
          <option value="Caution">Caution (60–79)</option>
          <option value="At-Risk">At-Risk (40–59)</option>
          <option value="Critical">Critical (0–39)</option>
        </select>

        <select
          value={fy}
          onChange={(e) => setFy(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white focus:outline-none focus:border-teal-600"
        >
          <option value="">Latest Available Year</option>
          {[...years].reverse().map((y) => (
            <option key={y} value={y}>
              FY {y}
            </option>
          ))}
        </select>

        <div className="flex gap-2">
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="flex-1 px-2.5 py-2 text-xs rounded-lg border border-slate-200 bg-white focus:outline-none focus:border-teal-600"
          >
            <option value="fin_guard_score">Sort: FinGuard Score</option>
            <option value="net_npa_ratio">Sort: Net NPA</option>
            <option value="car">Sort: CAR</option>
            <option value="roa">Sort: ROA</option>
            <option value="bank_name">Sort: Bank Name</option>
          </select>
          <button
            onClick={() => setSortOrder((o) => (o === "desc" ? "asc" : "desc"))}
            className="px-2.5 py-2 text-xs font-semibold rounded-lg border border-slate-200 bg-slate-50 hover:bg-slate-100"
            title="Toggle sort direction"
          >
            {sortOrder === "desc" ? "↓" : "↑"}
          </button>
        </div>
      </div>

      <DisclaimerBanner>
        Peer scores are normalized separately within Public Sector, Private Sector, and Small Finance Banks.
        Payments Banks do not maintain traditional lending books / Net NPA and are shown with raw ratios only.
      </DisclaimerBanner>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadBanks} />
      ) : (
        <>
          <div className="text-xs font-medium text-slate-500">Showing {banks.length} bank(s)</div>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {banks.map((b) => (
              <div
                key={b.bank_name}
                onClick={() => navigate(`/health/${encodeURIComponent(b.bank_name)}`)}
                className="card-surface p-5 hover:border-teal-600/50 hover:shadow-md transition cursor-pointer flex flex-col justify-between gap-4"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h2 className="text-sm font-bold text-slate-900 leading-snug">{b.bank_name}</h2>
                      <div className="text-xs text-slate-500 mt-0.5">{b.bank_type}</div>
                    </div>
                    <BandBadge band={b.score_band} />
                  </div>

                  <div className="mt-4 flex items-baseline justify-between">
                    <div>
                      <div className="text-[11px] text-slate-500">
                        FinGuard Score ({b.latest_scored_financial_year || b.latest_financial_year})
                      </div>
                      <div className="text-2xl font-bold text-slate-900">
                        {b.fin_guard_score !== null ? b.fin_guard_score.toFixed(2) : "Excluded"}
                      </div>
                    </div>
                    <TrendPill direction={b.trend_direction} delta={b.score_change} />
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs">
                  <div className="flex gap-3 text-slate-600">
                    <span>NPA: {b.net_npa_ratio !== null ? `${b.net_npa_ratio.toFixed(2)}%` : "N/A"}</span>
                    <span>CAR: {b.car !== null ? `${b.car.toFixed(1)}%` : "N/A"}</span>
                    <span>ROA: {b.roa !== null ? `${b.roa.toFixed(2)}%` : "N/A"}</span>
                  </div>
                  <span className="inline-flex items-center gap-1 font-semibold text-teal-700">
                    Profile <ArrowRight className="w-3.5 h-3.5" />
                  </span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

