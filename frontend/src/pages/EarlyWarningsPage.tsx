import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertTriangle, Check, CheckCheck, ExternalLink, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import type { AlertItem, BankSummary } from "../types/finguard";
import { DisclaimerBanner, ErrorState, LoadingState, SeverityBadge } from "../components/ui";

export function EarlyWarningsPage() {
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [banks, setBanks] = useState<BankSummary[]>([]);
  const [quarterlyCap, setQuarterlyCap] = useState<any>(null);
  const [unreadCount, setUnreadCount] = useState(0);
  const [severity, setSeverity] = useState("All");
  const [bankFilter, setBankFilter] = useState("All");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const loadAlerts = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAlerts({
        severity: severity !== "All" ? severity : undefined,
        bank_name: bankFilter !== "All" ? bankFilter : undefined,
        unread_only: unreadOnly,
      });
      setAlerts(res.alerts);
      setUnreadCount(res.unread_count);
      setQuarterlyCap(res.quarterly_capability);
    } catch (e: any) {
      setError(e?.message || "Failed to load alerts.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    api.listBanks().then((r) => setBanks(r.banks)).catch(() => {});
  }, []);

  useEffect(() => {
    loadAlerts();
  }, [severity, bankFilter, unreadOnly]);

  const handleMarkRead = async (id: number) => {
    await api.markAlertRead(id);
    await loadAlerts();
  };

  const handleMarkAll = async () => {
    await api.markAllAlertsRead();
    await loadAlerts();
  };

  const handleSync = async () => {
    await api.syncAlerts();
    await loadAlerts();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Early-Warning System</h1>
          <p className="text-sm text-slate-600 mt-1">
            Persistent SQLite alerts generated from ratio deterioration rules, annual ML forecasts, and verified news events.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleSync}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Rescan Rules
          </button>
          <button
            onClick={handleMarkAll}
            disabled={unreadCount === 0}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
          >
            <CheckCheck className="w-3.5 h-3.5" /> Mark All Read ({unreadCount})
          </button>
        </div>
      </div>

      {quarterlyCap && (
        <DisclaimerBanner title="Annual vs. Two-Quarter Warning Architecture" variant="warning">
          Quarterly financial ratio records detected:{" "}
          <strong>{quarterlyCap.quarterly_financial_data_available ? "Yes" : "No (Annual FY Data Only)"}</strong>.{" "}
          Financial forecasts are explicitly labeled as <strong>{quarterlyCap.financial_forecast_horizon}</strong>; FinGuard
          never fabricates quarterly balance-sheet figures. Quarterly-capable forecasting hooks are ready in the backend
          adapter, separate from {quarterlyCap.news_regulatory_horizon}.
        </DisclaimerBanner>
      )}

      {/* Filter Bar */}
      <div className="card-surface p-4 flex flex-wrap items-center gap-3">
        <select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white"
        >
          <option value="All">All Severities</option>
          <option value="Critical">Critical</option>
          <option value="High">High</option>
          <option value="Moderate">Moderate</option>
          <option value="Informational">Informational</option>
        </select>

        <select
          value={bankFilter}
          onChange={(e) => setBankFilter(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white max-w-xs"
        >
          <option value="All">All Banks</option>
          {banks.map((b) => (
            <option key={b.bank_name} value={b.bank_name}>
              {b.bank_name}
            </option>
          ))}
        </select>

        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 ml-auto cursor-pointer">
          <input
            type="checkbox"
            checked={unreadOnly}
            onChange={(e) => setUnreadOnly(e.target.checked)}
            className="rounded border-slate-300 text-teal-700 focus:ring-teal-600"
          />
          Unread alerts only
        </label>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadAlerts} />
      ) : alerts.length === 0 ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500">
          No alerts match your current filters.
        </div>
      ) : (
        <div className="space-y-3">
          {alerts.map((a) => (
            <div
              key={a.id}
              className={`card-surface p-5 space-y-2.5 ${!a.is_read ? "border-l-4 border-l-teal-600" : "opacity-85"}`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <SeverityBadge severity={a.severity} />
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[11px] font-medium">
                    {a.reporting_horizon}
                  </span>
                  <span className="text-xs text-slate-500">Period: {a.financial_year}</span>
                </div>
                <div className="flex items-center gap-2">
                  {!a.is_read && (
                    <button
                      onClick={() => handleMarkRead(a.id)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-slate-200 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Check className="w-3 h-3" /> Mark Read
                    </button>
                  )}
                  <button
                    onClick={() => navigate(`/health/${encodeURIComponent(a.bank_name)}`)}
                    className="text-xs font-semibold text-teal-700 hover:underline"
                  >
                    Open Bank Profile →
                  </button>
                </div>
              </div>

              <div className="flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <h2 className="text-sm font-bold text-slate-900">{a.title}</h2>
                  <p className="text-xs text-slate-700 mt-1">{a.explanation}</p>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2 border-t border-slate-100 text-xs text-slate-600">
                <div>
                  <strong>Trigger:</strong> {a.triggering_indicator}
                </div>
                <div>
                  <strong>Actual:</strong> {a.actual_value || "N/A"}
                  {a.previous_value ? ` (Prev: ${a.previous_value})` : ""}
                </div>
                <div>
                  <strong>Monitor:</strong> {a.recommended_action}
                </div>
              </div>

              {a.article_url && (
                <div className="text-xs">
                  <a
                    href={a.article_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-teal-700 font-semibold hover:underline"
                  >
                    Source: {a.source_name} ({a.source_published_at}) <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

