import type {
  AlertItem,
  BankProfileResponse,
  BankSummary,
  NewsArticleItem,
  OverviewResponse,
  PreferencesResponse,
  PredictionResponse,
  SimulationResponse,
} from "../types/finguard";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) msg = String(err.detail);
    } catch {
      // ignore json parse error
    }
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export function resolveDownloadUrl(downloadPath: string): string {
  if (downloadPath.startsWith("http")) return downloadPath;
  if (API_BASE.startsWith("http")) {
    const origin = new URL(API_BASE).origin;
    return `${origin}${downloadPath}`;
  }
  return downloadPath;
}

export const api = {
  getOverview: () => request<OverviewResponse>("/overview"),

  listBanks: (params?: {
    search?: string;
    bank_type?: string;
    health_category?: string;
    financial_year?: string;
    sort_by?: string;
    sort_order?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v) qs.set(k, v);
      });
    }
    const query = qs.toString() ? `?${qs.toString()}` : "";
    return request<{
      total: number;
      financial_years: string[];
      latest_financial_year: string;
      bank_types: string[];
      health_categories: string[];
      banks: BankSummary[];
    }>(`/banks${query}`);
  },

  getBankProfile: (bankName: string) =>
    request<BankProfileResponse>(`/banks/${encodeURIComponent(bankName)}`),

  simulate: (payload: {
    bank_name: string;
    financial_year?: string;
    net_npa_ratio: number;
    car: number;
    roa: number;
    cost_to_income: number;
  }) =>
    request<SimulationResponse>("/simulate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  compareBanks: (bankNames: string[]) =>
    request<{
      bank_count: number;
      peer_compatible: boolean;
      categories_present: string[];
      compatibility_warning: string | null;
      banks: Array<{
        summary: BankSummary;
        prediction: PredictionResponse;
        history: Array<{
          financial_year: string;
          fin_guard_score: number | null;
          net_npa_ratio: number | null;
          car: number | null;
          roa: number | null;
          cost_to_income: number | null;
        }>;
      }>;
      highlights: Record<
        string,
        {
          label: string;
          strongest_bank: string;
          strongest_value: number;
          weakest_bank: string;
          weakest_value: number;
        }
      >;
    }>("/compare", { method: "POST", body: JSON.stringify({ bank_names: bankNames }) }),

  getRankings: (params?: { financial_year?: string; bank_type?: string; sort_by?: string }) => {
    const qs = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v) qs.set(k, v);
      });
    }
    return request<{
      financial_year: string;
      previous_financial_year: string;
      available_years: string[];
      bank_type_filter: string;
      sort_by: string;
      total_ranked: number;
      highest_in_view: any;
      lowest_in_view: any;
      rankings: Array<{
        rank: number;
        bank_name: string;
        bank_type: string;
        financial_year: string;
        fin_guard_score: number;
        score_band: string;
        net_npa_ratio: number;
        car: number;
        roa: number;
        cost_to_income: number;
        previous_rank: number | null;
        rank_movement: number | null;
      }>;
      top_10_scheduled_commercial: Array<{
        bank_name: string;
        bank_type: string;
        fin_guard_score: number;
        score_band: string;
      }>;
      monitoring_required: Array<{
        bank_name: string;
        bank_type: string;
        fin_guard_score: number;
        score_band: string;
      }>;
      excluded_banks_count: number;
      excluded_banks: Array<{ bank_name: string; bank_type: string; reason: string }>;
      limitation_note: string;
    }>(`/rankings?${qs.toString()}`);
  },

  getPrediction: (bankName: string) =>
    request<PredictionResponse>(`/predictions/${encodeURIComponent(bankName)}`),

  getMlOverview: () =>
    request<{
      validation: any;
      ml_evaluation: {
        split_strategy: string;
        selected_model: string;
        selected_model_evaluation: any;
        model_beats_baseline: boolean;
        all_models_ranked: any[];
        limitations: string[];
      };
      global_feature_importance: Array<{
        feature: string;
        label: string;
        importance_mae_drop: number;
        std: number;
      }>;
    }>("/ml/overview"),

  getAlerts: (params?: { severity?: string; bank_name?: string; unread_only?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.severity) qs.set("severity", params.severity);
    if (params?.bank_name) qs.set("bank_name", params.bank_name);
    if (params?.unread_only) qs.set("unread_only", "true");
    return request<{
      unread_count: number;
      total_count: number;
      quarterly_capability: {
        quarterly_financial_data_available: boolean;
        financial_forecast_horizon: string;
        second_year_forecast_enabled: boolean;
        second_year_rationale: string;
        news_regulatory_horizon: string;
      };
      alerts: AlertItem[];
    }>(`/alerts?${qs.toString()}`);
  },

  syncAlerts: () => request<{ new_alerts_generated: number; total_alerts: number; unread_alerts: number }>("/alerts/sync", { method: "POST" }),
  markAlertRead: (id: number) => request<{ id: number; is_read: boolean }>(`/alerts/${id}/read`, { method: "POST" }),
  markAllAlertsRead: () => request<{ marked_read: number }>("/alerts/read-all", { method: "POST" }),

  getNews: (params?: { bank_name?: string; sentiment?: string; event_category?: string }) => {
    const qs = new URLSearchParams();
    if (params?.bank_name) qs.set("bank_name", params.bank_name);
    if (params?.sentiment) qs.set("sentiment", params.sentiment);
    if (params?.event_category) qs.set("event_category", params.event_category);
    return request<{
      total: number;
      total_stored: number;
      sentiment_distribution: Record<string, number>;
      live_enabled: boolean;
      newsapi_configured: boolean;
      rss_sources_count: number;
      articles: NewsArticleItem[];
    }>(`/news?${qs.toString()}`);
  },

  refreshNews: () =>
    request<{
      news_sync: {
        live_enabled: boolean;
        fetched_new: number;
        total_stored: number;
        feed_errors: string[];
        status_message: string;
      };
      alerts_sync: { new_alerts_generated: number; total_alerts: number; unread_alerts: number };
    }>("/news/refresh", { method: "POST" }),

  generateReport: (payload: {
    bank_name: string;
    financial_year?: string;
    historical_period: string;
    report_format: "pdf" | "xlsx";
  }) =>
    request<{
      id: number;
      bank_name: string;
      financial_year: string;
      historical_period: string;
      report_format: string;
      filename: string;
      file_size_bytes: number;
      created_at: string;
      download_url: string;
    }>("/reports/generate", { method: "POST", body: JSON.stringify(payload) }),

  generateComparisonReport: (bankNames: string[]) =>
    request<{ filename: string; file_size_bytes: number; download_url: string }>("/reports/compare", {
      method: "POST",
      body: JSON.stringify({ bank_names: bankNames }),
    }),

  listReports: () =>
    request<{
      reports: Array<{
        id: number;
        bank_name: string;
        financial_year: string;
        historical_period: string;
        report_format: string;
        filename: string;
        file_size_bytes: number;
        created_at: string;
        download_url: string;
      }>;
    }>("/reports"),

  getPreferences: () => request<PreferencesResponse>("/preferences"),
  updatePreferences: (payload: Partial<PreferencesResponse>) =>
    request<PreferencesResponse>("/preferences", { method: "PUT", body: JSON.stringify(payload) }),
  recordRecentBank: (bankName: string) =>
    request<{ recently_viewed: string[] }>(`/recent-banks/${encodeURIComponent(bankName)}`, { method: "POST" }),
  saveBank: (bankName: string) =>
    request<{ saved: boolean; bank_name: string }>(`/saved-banks/${encodeURIComponent(bankName)}`, { method: "POST" }),
  unsaveBank: (bankName: string) =>
    request<{ saved: boolean; bank_name: string }>(`/saved-banks/${encodeURIComponent(bankName)}`, { method: "DELETE" }),
};

