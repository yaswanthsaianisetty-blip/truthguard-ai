import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  Calendar,
  ExternalLink,
  Eye,
  History,
  Loader2,
  Search,
  Trash2,
} from "lucide-react";
import { deleteReportById, fetchHistory, fetchReportById } from "../services/api";
import VerdictBadge from "./VerdictBadge";

export default function HistoryPage({ onOpenReport, onStartAnalyze }) {
  const [items, setItems] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadingId, setLoadingId] = useState(null);
  const [errorMsg, setErrorMsg] = useState("");

  const loadHistory = async (query = "") => {
    setLoading(true);
    setErrorMsg("");
    try {
      const data = await fetchHistory(query);
      setItems(data.analyses || []);
    } catch (err) {
      setErrorMsg(err.message || "Failed to load analysis history.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory("");
  }, []);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    loadHistory(searchTerm);
  };

  const handleOpen = async (analysisId) => {
    setLoadingId(analysisId);
    setErrorMsg("");
    try {
      const fullReport = await fetchReportById(analysisId);
      onOpenReport(fullReport);
    } catch (err) {
      setErrorMsg(err.message || "Could not load the selected report.");
    } finally {
      setLoadingId(null);
    }
  };

  const handleDelete = async (analysisId) => {
    setErrorMsg("");
    try {
      await deleteReportById(analysisId);
      setItems((prev) => prev.filter((item) => item.analysis_id !== analysisId));
    } catch (err) {
      setErrorMsg(err.message || "Could not delete report.");
    }
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-cyan-400">
            <History className="w-3.5 h-3.5" />
            SQLite Audit Archive
          </div>
          <h1 className="text-3xl font-bold text-white">Analysis History</h1>
          <p className="text-sm text-slate-400">
            Revisit previous fact-checking reports, claim verdicts, and verified
            source links.
          </p>
        </div>

        <form onSubmit={handleSearchSubmit} className="flex gap-2 w-full sm:w-80">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search title or URL..."
              className="w-full pl-9 pr-3 py-2.5 rounded-xl bg-navy-900 border border-slate-700 focus:border-cyan-400 text-sm text-white placeholder-slate-500 outline-none"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2.5 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 border border-cyan-500/35 text-sm font-medium transition-colors"
          >
            Search
          </button>
        </form>
      </div>

      {errorMsg && (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-rose-500/10 border border-rose-500/40 text-rose-200 text-sm">
          <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
          <p>{errorMsg}</p>
        </div>
      )}

      {loading ? (
        <div className="glass-card rounded-2xl border border-slate-800 p-12 flex items-center justify-center gap-3 text-slate-300">
          <Loader2 className="w-5 h-5 animate-spin text-cyan-400" />
          <span>Loading saved verification reports...</span>
        </div>
      ) : items.length === 0 ? (
        <div className="glass-card rounded-2xl border border-slate-800 p-12 text-center space-y-4">
          <p className="text-slate-300 font-medium">
            No saved fact-checking reports found.
          </p>
          <p className="text-sm text-slate-500">
            Analyze an article or claim to store your first report in SQLite.
          </p>
          <button
            type="button"
            onClick={onStartAnalyze}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 border border-cyan-500/40 text-sm font-semibold transition-colors"
          >
            Verify an Article
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => {
            const counts = item.verdict_counts || {};
            return (
              <div
                key={item.analysis_id}
                className="glass-card rounded-2xl border border-slate-800/90 hover:border-cyan-500/35 p-5 sm:p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-5 transition-all"
              >
                <div className="space-y-2 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <VerdictBadge verdict={item.overall_verdict} size="sm" />
                    <span className="inline-flex items-center gap-1 text-xs font-mono text-slate-400">
                      <Calendar className="w-3.5 h-3.5 text-slate-500" />
                      {new Date(item.analyzed_at).toLocaleString()}
                    </span>
                    <span className="text-xs font-mono text-slate-400">
                      · {item.total_claims} claim(s)
                    </span>
                  </div>

                  <h3 className="text-lg font-semibold text-white truncate">
                    {item.article_title}
                  </h3>

                  <p className="text-xs text-slate-400 line-clamp-2">
                    {item.overall_assessment}
                  </p>

                  <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] font-mono">
                    <span className="text-emerald-400">
                      Supported: {counts.SUPPORTED || 0}
                    </span>
                    <span className="text-rose-400">
                      False: {counts.FALSE || 0}
                    </span>
                    <span className="text-orange-400">
                      Misleading: {counts.MISLEADING || 0}
                    </span>
                    <span className="text-amber-400">
                      Outdated: {counts.OUTDATED || 0}
                    </span>
                    <span className="text-slate-400">
                      Unverified: {counts.UNVERIFIED || 0}
                    </span>
                    {item.source_url && (
                      <a
                        href={item.source_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-cyan-400 hover:text-cyan-300"
                      >
                        Source <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2.5 shrink-0">
                  <button
                    type="button"
                    disabled={loadingId === item.analysis_id}
                    onClick={() => handleOpen(item.analysis_id)}
                    className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 border border-cyan-500/35 text-xs font-semibold transition-colors"
                  >
                    {loadingId === item.analysis_id ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Eye className="w-3.5 h-3.5" />
                    )}
                    View Report
                  </button>

                  <button
                    type="button"
                    onClick={() => handleDelete(item.analysis_id)}
                    title="Delete report"
                    className="p-2.5 rounded-xl bg-slate-800/80 hover:bg-rose-500/20 text-slate-400 hover:text-rose-300 border border-slate-700 hover:border-rose-500/40 transition-colors"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
