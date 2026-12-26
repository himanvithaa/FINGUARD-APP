import React from "react";
import { AlertTriangle, ArrowDownRight, ArrowUpRight, Info, Loader2, Minus, ShieldAlert } from "lucide-react";
import type { AlertSeverity, ScoreBand } from "../types/finguard";

export function BandBadge({ band }: { band: ScoreBand | string | null | undefined }) {
  if (!band) {
    return (
      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200">
        Not Scored
      </span>
    );
  }
  const styles: Record<string, string> = {
    Safe: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Caution: "bg-amber-50 text-amber-700 border-amber-200",
    "At-Risk": "bg-orange-50 text-orange-700 border-orange-200",
    Critical: "bg-rose-50 text-rose-700 border-rose-200",
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${styles[band] || styles.Caution}`}>
      {band}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: AlertSeverity | string }) {
  const styles: Record<string, string> = {
    Critical: "bg-rose-50 text-rose-700 border-rose-200",
    High: "bg-orange-50 text-orange-700 border-orange-200",
    Moderate: "bg-amber-50 text-amber-700 border-amber-200",
    Informational: "bg-sky-50 text-sky-700 border-sky-200",
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${styles[severity] || styles.Informational}`}>
      {severity}
    </span>
  );
}

export function SentimentBadge({ sentiment }: { sentiment: "Positive" | "Neutral" | "Negative" }) {
  const styles = {
    Positive: "bg-emerald-50 text-emerald-700 border-emerald-200",
    Neutral: "bg-slate-100 text-slate-700 border-slate-200",
    Negative: "bg-rose-50 text-rose-700 border-rose-200",
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${styles[sentiment]}`}>
      {sentiment}
    </span>
  );
}

export function TrendPill({
  direction,
  delta,
}: {
  direction: string;
  delta?: number | null;
}) {
  if (direction === "Improving") {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
        <ArrowUpRight className="w-3.5 h-3.5" />
        Improving{delta !== undefined && delta !== null ? ` (${delta > 0 ? "+" : ""}${delta.toFixed(2)})` : ""}
      </span>
    );
  }
  if (direction === "Deteriorating") {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-semibold text-rose-700">
        <ArrowDownRight className="w-3.5 h-3.5" />
        Deteriorating{delta !== undefined && delta !== null ? ` (${delta.toFixed(2)})` : ""}
      </span>
    );
  }
  if (direction === "Stable") {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-600">
        <Minus className="w-3.5 h-3.5" />
        Stable{delta !== undefined && delta !== null ? ` (${delta >= 0 ? "+" : ""}${delta.toFixed(2)})` : ""}
      </span>
    );
  }
  return <span className="text-xs text-slate-400">No prior comparable FY</span>;
}

export function LoadingState({ message = "Loading FinGuard intelligence..." }: { message?: string }) {
  return (
    <div className="card-surface p-10 flex flex-col items-center justify-center text-slate-500 gap-3">
      <Loader2 className="w-7 h-7 animate-spin text-teal-700" />
      <p className="text-sm font-medium">{message}</p>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="card-surface p-6 border-rose-200 bg-rose-50/40 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
      <div className="flex items-start gap-3">
        <ShieldAlert className="w-5 h-5 text-rose-600 mt-0.5 shrink-0" />
        <div>
          <h3 className="text-sm font-semibold text-rose-900">Unable to complete request</h3>
          <p className="text-sm text-rose-700 mt-0.5">{message}</p>
        </div>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-white border border-rose-200 text-rose-700 hover:bg-rose-50 transition"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function DisclaimerBanner({
  title = "FinGuard Methodology Note",
  children,
  variant = "info",
}: {
  title?: string;
  children: React.ReactNode;
  variant?: "info" | "warning";
}) {
  const isWarn = variant === "warning";
  return (
    <div
      className={`rounded-xl border px-4 py-3 text-xs leading-relaxed flex items-start gap-3 ${
        isWarn
          ? "bg-amber-50/70 border-amber-200 text-amber-950"
          : "bg-slate-100/80 border-slate-200 text-slate-700"
      }`}
    >
      {isWarn ? (
        <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
      ) : (
        <Info className="w-4 h-4 text-slate-500 shrink-0 mt-0.5" />
      )}
      <div>
        <span className="font-semibold">{title}: </span>
        {children}
      </div>
    </div>
  );
}

