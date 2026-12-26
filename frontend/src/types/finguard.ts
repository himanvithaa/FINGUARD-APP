export type ScoreBand = "Safe" | "Caution" | "At-Risk" | "Critical";
export type AlertSeverity = "Critical" | "High" | "Moderate" | "Informational";

export interface BankSummary {
  bank_name: string;
  bank_type: string;
  latest_financial_year: string;
  latest_scored_financial_year: string | null;
  fin_guard_score: number | null;
  score_band: ScoreBand | null;
  previous_score: number | null;
  score_change: number | null;
  trend_direction: "Improving" | "Deteriorating" | "Stable" | "Unavailable";
  score_eligible: boolean;
  exclusion_reason: string | null;
  net_npa_ratio: number | null;
  car: number | null;
  roa: number | null;
  cost_to_income: number | null;
  available_years_count: number;
  scored_years_count: number;
}

export interface OverviewResponse {
  total_banks_covered: number;
  scorable_banks_latest_fy: number;
  total_historical_records: number;
  total_scored_records: number;
  latest_financial_year: string;
  average_finguard_score_latest_fy: number;
  improving_banks_count: number;
  deteriorating_banks_count: number;
  stable_banks_count: number;
  latest_fy_band_distribution: Record<string, number>;
  quarterly_data_available: boolean;
  data_coverage_years: string;
  unread_alerts_count: number;
  active_alerts_count: number;
  top_alerts: Array<{
    id: number;
    bank_name: string;
    severity: AlertSeverity;
    title: string;
    financial_year: string;
    triggering_indicator: string;
  }>;
  latest_news: Array<{
    id: number;
    headline: string;
    source: string;
    published_at: string;
    related_bank: string | null;
    sentiment: "Positive" | "Neutral" | "Negative";
    event_category: string;
    article_url: string;
  }>;
}

export interface PredictionFactor {
  feature: string;
  label: string;
  value: number;
  impact_points: number;
  direction: "positive" | "negative" | "neutral";
  unit_note: string;
}

export interface PredictionResponse {
  bank_name: string;
  bank_type?: string;
  eligible: boolean;
  reason?: string;
  base_financial_year?: string;
  target_financial_year?: string;
  forecast_horizon: string;
  quarterly_data_available: boolean;
  current_score?: number;
  current_band?: ScoreBand;
  predicted_next_year_score?: number;
  predicted_band?: ScoreBand;
  expected_score_change?: number;
  trajectory_status?: "Improving" | "Stable" | "Deteriorating";
  top_factors?: PredictionFactor[];
  limitations?: string[];
  disclaimer: string;
  model_summary: {
    model_name: string;
    formulation?: string;
    test_metrics: { mae: number; rmse: number; r2: number };
    baseline_metrics: { mae: number; rmse: number; r2: number };
    model_beats_baseline: boolean;
    category_evaluation?: {
      count: number;
      model: { mae: number; rmse: number; r2: number };
      persistence_baseline: { mae: number; rmse: number; r2: number };
      beats_baseline_mae: boolean;
      beats_baseline_rmse: boolean;
    };
  };
}

export interface BankHistoryPoint {
  financial_year: string;
  bank_type: string;
  net_npa_ratio: number | null;
  car: number | null;
  roa: number | null;
  cost_to_income: number | null;
  score_eligible: boolean;
  exclusion_reason: string | null;
  suspicious_flags: string | null;
  fin_guard_score: number | null;
  score_band: ScoreBand | null;
  sub_scores: {
    net_npa: number | null;
    car: number | null;
    roa: number | null;
    cost_to_income: number | null;
  };
}

export interface BankProfileResponse {
  summary: BankSummary;
  category_reclassification_note: string | null;
  indicator_glossary: Record<
    string,
    { name: string; weight: string; direction: string; plain_english: string }
  >;
  history: BankHistoryPoint[];
  health_explanation: {
    improving_factors: string[];
    deteriorating_factors: string[];
    highest_risk_indicator: { indicator: string; peer_sub_score: number; note: string } | null;
    why_score_changed: string;
    what_to_monitor_next: string[];
    causation_disclaimer: string;
  };
  prediction: PredictionResponse;
  methodology_note: string;
}

export interface SimulationResponse {
  is_simulation: boolean;
  bank_name: string;
  bank_type: string;
  reference_financial_year: string;
  original_score: number | null;
  original_band: ScoreBand | null;
  original_eligible: boolean;
  simulated_score: number;
  simulated_band: ScoreBand;
  score_difference: number | null;
  band_changed: boolean | null;
  simulated_sub_scores: Record<string, number>;
  disclaimer: string;
}

export interface AlertItem {
  id: number;
  bank_name: string;
  severity: AlertSeverity;
  source_type: "financial_rule" | "ml_prediction" | "news_event";
  reporting_horizon: string;
  financial_year: string;
  triggering_indicator: string;
  actual_value: string | null;
  previous_value: string | null;
  title: string;
  explanation: string;
  recommended_action: string;
  source_name: string | null;
  source_published_at: string | null;
  article_url: string | null;
  is_read: boolean;
  created_at: string;
}

export interface NewsArticleItem {
  id: number;
  headline: string;
  summary: string;
  published_at: string;
  source: string;
  related_bank: string | null;
  event_category: string;
  sentiment: "Positive" | "Neutral" | "Negative";
  sentiment_score: number;
  sentiment_reason: string;
  article_url: string;
}

export interface PreferencesResponse {
  default_bank_category: string;
  alert_min_severity: string;
  news_live_enabled: boolean;
  recently_viewed: string[];
  saved_banks: string[];
  updated_at: string;
}

