import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { api, resolveDownloadUrl } from "../services/api";
import type { BankSummary } from "../types/finguard";
import { DisclaimerBanner, LoadingState } from "../components/ui";

export function ReportsPage() {
  const [banks, setBanks] = useState<BankSummary[]>([]);
  const [years, setYears] = useState<string[]>([]);
  const [selectedBank, setSelectedBank] = useState("HDFC BANK LIMITED");
  const [selectedFy, setSelectedFy] = useState("");
  const [period, setPeriod] = useState("all");
  const [format, setFormat] = useState<"pdf" | "xlsx">("pdf");
  const [history, setHistory] = useState<any[]>([]);
  const [generating, setGenerating] = useState(false);
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    setLoading(true);
    try {
      const [bk, rep] = await Promise.all([api.listBanks(), api.listReports()]);
      setBanks(bk.banks);
      setYears(bk.financial_years);
      setHistory(rep.reports);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    try {
      const res = await api.generateReport({
        bank_name: selectedBank,
        financial_year: selectedFy || undefined,
        historical_period: period,
        report_format: format,
      });
      await loadData();
      window.open(resolveDownloadUrl(res.download_url), "_blank");
    } catch (err: any) {
      alert(err?.message || "Failed to generate report.");
    } finally {
      setGenerating(false);
    }
  };

  if (loading) return <LoadingState message="Loading report generator..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Downloadable Bank Reports</h1>
        <p className="text-sm text-slate-600 mt-1">
          Generate FinGuard-branded PDF dossiers or multi-sheet Excel workbooks backed exclusively by verified data.
        </p>
      </div>

      <form onSubmit={handleGenerate} className="card-surface p-6 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">Select Bank</span>
            <select
              value={selectedBank}
              onChange={(e) => setSelectedBank(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
            >
              {banks.map((b) => (
                <option key={b.bank_name} value={b.bank_name}>
                  {b.bank_name}
                </option>
              ))}
            </select>
          </label>

          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">Snapshot Financial Year</span>
            <select
              value={selectedFy}
              onChange={(e) => setSelectedFy(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
            >
              <option value="">Latest Available Year</option>
              {[...years].reverse().map((y) => (
                <option key={y} value={y}>
                  FY {y}
                </option>
              ))}
            </select>
          </label>

          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">Historical Window</span>
            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
            >
              <option value="all">Full Available History</option>
              <option value="last_5">Last 5 Financial Years</option>
              <option value="last_3">Last 3 Financial Years</option>
            </select>
          </label>

          <label className="text-xs space-y-1.5">
            <span className="font-semibold text-slate-700 block">Format</span>
            <select
              value={format}
              onChange={(e) => setFormat(e.target.value as "pdf" | "xlsx")}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white text-sm"
            >
              <option value="pdf">PDF Intelligence Report (.pdf)</option>
              <option value="xlsx">Excel Multi-Sheet Workbook (.xlsx)</option>
            </select>
          </label>
        </div>

        <button
          type="submit"
          disabled={generating}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
        >
          <Download className="w-4 h-4" />
          {generating ? "Generating Report..." : `Generate & Download ${format.toUpperCase()} Report`}
        </button>
      </form>

      <DisclaimerBanner>
        PDF dossiers include FinGuard branding, overview, 4 indicators, historical trend chart, AI annual projection,
        early-warning alerts, matched news, risk explanation, methodology, and regulatory disclaimers.
      </DisclaimerBanner>

      {/* Report History */}
      <section className="card-surface overflow-x-auto">
        <div className="px-5 py-3.5 border-b border-slate-100 text-sm font-bold text-slate-900">
          Generated Reports Archive ({history.length})
        </div>
        {history.length === 0 ? (
          <div className="p-6 text-xs text-slate-500 text-center">No reports generated yet.</div>
        ) : (
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
              <tr>
                <th className="py-2.5 px-4 font-semibold">Bank</th>
                <th className="py-2.5 px-4 font-semibold">FY</th>
                <th className="py-2.5 px-4 font-semibold">Period</th>
                <th className="py-2.5 px-4 font-semibold">Format</th>
                <th className="py-2.5 px-4 font-semibold">Size</th>
                <th className="py-2.5 px-4 font-semibold">Download</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {history.map((r) => (
                <tr key={r.id}>
                  <td className="py-2.5 px-4 font-semibold text-slate-900">{r.bank_name}</td>
                  <td className="py-2.5 px-4">{r.financial_year}</td>
                  <td className="py-2.5 px-4">{r.historical_period}</td>
                  <td className="py-2.5 px-4 uppercase font-semibold">
                    <span className="inline-flex items-center gap-1">
                      {r.report_format === "pdf" ? (
                        <FileText className="w-3.5 h-3.5 text-rose-600" />
                      ) : (
                        <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-700" />
                      )}
                      {r.report_format}
                    </span>
                  </td>
                  <td className="py-2.5 px-4 text-slate-500">{(r.file_size_bytes / 1024).toFixed(1)} KB</td>
                  <td className="py-2.5 px-4">
                    <a
                      href={resolveDownloadUrl(r.download_url)}
                      target="_blank"
                      rel="noreferrer"
                      className="text-teal-700 font-semibold hover:underline"
                    >
                      Download
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}

