import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ExternalLink, Newspaper, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import type { BankSummary, NewsArticleItem } from "../types/finguard";
import { DisclaimerBanner, ErrorState, LoadingState, SentimentBadge } from "../components/ui";

const EVENT_CATEGORIES = [
  "All",
  "RBI regulatory action",
  "Financial results",
  "NPA-related developments",
  "Credit rating changes",
  "Fraud investigations",
  "Management changes",
  "Mergers and acquisitions",
  "Capital raising",
  "Liquidity-related developments",
  "General banking",
];

export function NewsSentimentPage() {
  const [articles, setArticles] = useState<NewsArticleItem[]>([]);
  const [banks, setBanks] = useState<BankSummary[]>([]);
  const [sentimentDist, setSentimentDist] = useState<Record<string, number>>({});
  const [bankFilter, setBankFilter] = useState("All");
  const [sentimentFilter, setSentimentFilter] = useState("All");
  const [catFilter, setCatFilter] = useState("All");
  const [syncMessage, setSyncMessage] = useState<string | null>(null);
  const [liveEnabled, setLiveEnabled] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const loadNews = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getNews({
        bank_name: bankFilter !== "All" ? bankFilter : undefined,
        sentiment: sentimentFilter !== "All" ? sentimentFilter : undefined,
        event_category: catFilter !== "All" ? catFilter : undefined,
      });
      setArticles(res.articles);
      setSentimentDist(res.sentiment_distribution);
      setLiveEnabled(res.live_enabled);
    } catch (e: any) {
      setError(e?.message || "Failed to load banking news.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    api.listBanks().then((r) => setBanks(r.banks)).catch(() => {});
  }, []);

  useEffect(() => {
    loadNews();
  }, [bankFilter, sentimentFilter, catFilter]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setSyncMessage(null);
    try {
      const res = await api.refreshNews();
      setSyncMessage(res.news_sync.status_message);
      await loadNews();
    } catch (e: any) {
      setSyncMessage(e?.message || "News refresh failed.");
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Banking News & Sentiment Zone</h1>
          <p className="text-sm text-slate-600 mt-1">
            Verified RBI releases and Indian financial publications classified with explainable sentiment.
          </p>
        </div>

        <button
          onClick={handleRefresh}
          disabled={refreshing}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-teal-700 text-white text-xs font-semibold hover:bg-teal-800 disabled:opacity-50 self-start"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? "animate-spin" : ""}`} />
          {refreshing ? "Fetching Live Feeds..." : "Fetch Live Banking News"}
        </button>
      </div>

      {!liveEnabled && (
        <DisclaimerBanner title="Live Retrieval Disabled" variant="warning">
          Live RSS news retrieval is turned off in Settings or `.env`. Enable it to fetch fresh updates.
        </DisclaimerBanner>
      )}

      {syncMessage && (
        <DisclaimerBanner title="Feed Sync Status">{syncMessage}</DisclaimerBanner>
      )}

      {/* Sentiment Distribution Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="card-surface p-4 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-600">Positive Headlines</span>
          <span className="text-xl font-bold text-emerald-700">{sentimentDist.Positive || 0}</span>
        </div>
        <div className="card-surface p-4 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-600">Neutral / Informational</span>
          <span className="text-xl font-bold text-slate-700">{sentimentDist.Neutral || 0}</span>
        </div>
        <div className="card-surface p-4 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-600">Negative / Risk Events</span>
          <span className="text-xl font-bold text-rose-700">{sentimentDist.Negative || 0}</span>
        </div>
      </div>

      {/* Filters */}
      <div className="card-surface p-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <select
          value={bankFilter}
          onChange={(e) => setBankFilter(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white"
        >
          <option value="All">All Banks / Sector News</option>
          {banks.map((b) => (
            <option key={b.bank_name} value={b.bank_name}>
              {b.bank_name}
            </option>
          ))}
        </select>

        <select
          value={sentimentFilter}
          onChange={(e) => setSentimentFilter(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white"
        >
          <option value="All">All Sentiments</option>
          <option value="Positive">Positive</option>
          <option value="Neutral">Neutral</option>
          <option value="Negative">Negative</option>
        </select>

        <select
          value={catFilter}
          onChange={(e) => setCatFilter(e.target.value)}
          className="px-3 py-2 text-xs rounded-lg border border-slate-200 bg-white"
        >
          {EVENT_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c === "All" ? "All Event Categories" : c}
            </option>
          ))}
        </select>
      </div>

      <DisclaimerBanner>
        FinGuard never fabricates news articles. Explainable sentiment summarizes wording polarity and regulatory risk
        cues and does not establish financial deterioration or causal proof on its own.
      </DisclaimerBanner>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadNews} />
      ) : articles.length === 0 ? (
        <div className="card-surface p-8 text-center space-y-3">
          <Newspaper className="w-8 h-8 text-slate-400 mx-auto" />
          <p className="text-sm text-slate-600">No articles match the current filter criteria.</p>
          <button
            onClick={handleRefresh}
            className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
          >
            Fetch Latest Verified Articles
          </button>
        </div>
      ) : (
        <div className="space-y-3">
          {articles.map((art) => (
            <article key={art.id} className="card-surface p-5 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="font-semibold text-slate-700">{art.source}</span>
                  <span className="text-slate-300">·</span>
                  <span className="text-slate-500">{art.published_at}</span>
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-medium text-[11px]">
                    {art.event_category}
                  </span>
                  {art.related_bank && (
                    <button
                      onClick={() => navigate(`/health/${encodeURIComponent(art.related_bank!)}`)}
                      className="px-2 py-0.5 rounded bg-teal-50 text-teal-800 border border-teal-200 font-semibold text-[11px] hover:bg-teal-100"
                    >
                      {art.related_bank}
                    </button>
                  )}
                </div>
                <SentimentBadge sentiment={art.sentiment} />
              </div>

              <h2 className="text-sm sm:text-base font-bold text-slate-900">{art.headline}</h2>
              <p className="text-xs text-slate-600 leading-relaxed">{art.summary}</p>

              <div className="pt-2 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px]">
                <span className="text-slate-500 italic">{art.sentiment_reason}</span>
                <a
                  href={art.article_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 font-semibold text-teal-700 hover:underline shrink-0"
                >
                  Original Source <ExternalLink className="w-3 h-3" />
                </a>
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

