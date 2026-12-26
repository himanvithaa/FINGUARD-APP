import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bookmark, CheckCircle2, Trash2 } from "lucide-react";
import { api } from "../services/api";
import type { PreferencesResponse } from "../types/finguard";
import { DisclaimerBanner, ErrorState, LoadingState } from "../components/ui";

export function SettingsPage() {
  const [prefs, setPrefs] = useState<PreferencesResponse | null>(null);
  const [validation, setValidation] = useState<any>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [pr, ml] = await Promise.all([api.getPreferences(), api.getMlOverview()]);
      setPrefs(pr);
      setValidation(ml.validation);
    } catch (e: any) {
      setError(e?.message || "Failed to load settings.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSavePrefs = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prefs) return;
    const updated = await api.updatePreferences({
      default_bank_category: prefs.default_bank_category,
      alert_min_severity: prefs.alert_min_severity,
      news_live_enabled: prefs.news_live_enabled,
    });
    setPrefs(updated);
    setSavedMsg("Preferences persisted to SQLite database.");
    setTimeout(() => setSavedMsg(null), 3500);
  };

  const handleRemoveSaved = async (name: string) => {
    await api.unsaveBank(name);
    await load();
  };

  if (loading) return <LoadingState message="Loading FinGuard settings..." />;
  if (error || !prefs) return <ErrorState message={error || "Settings unavailable"} onRetry={load} />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Settings & Data Integrity Audit</h1>
        <p className="text-sm text-slate-600 mt-1">
          Configure persistent preferences, manage saved banks, and inspect verified dataset quality diagnostics.
        </p>
      </div>

      <form onSubmit={handleSavePrefs} className="card-surface p-6 space-y-4">
        <h2 className="text-base font-bold text-slate-900">Application Preferences (Persisted in SQLite)</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">Default Peer Ranking Category</span>
            <select
              value={prefs.default_bank_category}
              onChange={(e) => setPrefs({ ...prefs, default_bank_category: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
            >
              <option value="Private Sector Bank">Private Sector Bank</option>
              <option value="Public Sector Bank">Public Sector Bank</option>
              <option value="Small Finance Bank">Small Finance Bank</option>
            </select>
          </label>

          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">Minimum Alert Severity</span>
            <select
              value={prefs.alert_min_severity}
              onChange={(e) => setPrefs({ ...prefs, alert_min_severity: e.target.value })}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
            >
              <option value="Informational">Informational (All)</option>
              <option value="Moderate">Moderate+</option>
              <option value="High">High+</option>
              <option value="Critical">Critical Only</option>
            </select>
          </label>

          <label className="flex items-center gap-2.5 text-xs font-semibold text-slate-700 pt-6">
            <input
              type="checkbox"
              checked={prefs.news_live_enabled}
              onChange={(e) => setPrefs({ ...prefs, news_live_enabled: e.target.checked })}
              className="rounded border-slate-300 text-teal-700"
            />
            Enable Live RSS News Sync Preference
          </label>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="submit"
            className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
          >
            Save Preferences
          </button>
          {savedMsg && (
            <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
              <CheckCircle2 className="w-4 h-4" /> {savedMsg}
            </span>
          )}
        </div>
      </form>

      {/* Saved / Watchlisted Banks */}
      <section className="card-surface p-6 space-y-3">
        <div className="flex items-center gap-2">
          <Bookmark className="w-4 h-4 text-teal-700" />
          <h2 className="text-base font-bold text-slate-900">Saved Watchlist Banks ({prefs.saved_banks.length})</h2>
        </div>
        {prefs.saved_banks.length === 0 ? (
          <p className="text-xs text-slate-500">
            You have no saved banks yet. Open any Bank Health Profile and click "Save" to bookmark it here.
          </p>
        ) : (
          <div className="divide-y divide-slate-100">
            {prefs.saved_banks.map((b) => (
              <div key={b} className="py-2.5 flex items-center justify-between text-xs">
                <button
                  onClick={() => navigate(`/health/${encodeURIComponent(b)}`)}
                  className="font-semibold text-slate-900 hover:underline"
                >
                  {b}
                </button>
                <button
                  onClick={() => handleRemoveSaved(b)}
                  className="inline-flex items-center gap-1 text-rose-600 hover:underline"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Remove
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Live Dataset Validation Audit Summary */}
      {validation && (
        <section className="card-surface p-6 space-y-3">
          <h2 className="text-base font-bold text-slate-900">Dataset Validation & Integrity Audit</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Validation Status</div>
              <div className="font-bold text-emerald-700 mt-0.5">{validation.valid ? "PASS (Zero Corruption)" : "Failed"}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Duplicate Bank-Year Rows</div>
              <div className="font-bold text-slate-900 mt-0.5">
                {validation.excel.duplicates_cleaned} (Historical) / {validation.ml_csv.duplicates} (ML CSV)
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Chronological Target Mismatches</div>
              <div className="font-bold text-slate-900 mt-0.5">
                {validation.ml_csv.target_alignment.fy_target_mismatches}
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Quarterly Financial Records</div>
              <div className="font-bold text-slate-900 mt-0.5">
                {validation.excel.has_quarterly_records ? "Present" : "None (Annual Only)"}
              </div>
            </div>
          </div>

          <DisclaimerBanner>
            API secrets (such as optional NewsAPI keys) remain strictly server-side inside `.env` and are never exposed
            to client bundles.
          </DisclaimerBanner>
        </section>
      )}
    </div>
  );
}

