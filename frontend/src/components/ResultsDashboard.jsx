import React, { useState } from "react";
import {
  ArrowLeft,
  Calendar,
  Download,
  ExternalLink,
  Globe,
  Layers,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import ClaimCard from "./ClaimCard";
import VerdictBadge from "./VerdictBadge";

const STAT_CARDS = [
  { key: "SUPPORTED", label: "Supported", color: "text-emerald-400 border-emerald-500/30 bg-emerald-500/10" },
  { key: "FALSE", label: "False", color: "text-rose-400 border-rose-500/30 bg-rose-500/10" },
  { key: "MISLEADING", label: "Misleading", color: "text-orange-400 border-orange-500/30 bg-orange-500/10" },
  { key: "OUTDATED", label: "Outdated", color: "text-amber-400 border-amber-500/30 bg-amber-500/10" },
  { key: "UNVERIFIED", label: "Unverified", color: "text-slate-300 border-slate-600/50 bg-slate-700/20" },
];

export default function ResultsDashboard({ report, onAnalyzeNew, onBackToHistory }) {
  const [filterVerdict, setFilterVerdict] = useState("ALL");

  if (!report) return null;

  const summary = report.summary || {};
  const counts = summary.verdict_counts || {};
  const claims = report.claims || [];

  const filteredClaims =
    filterVerdict === "ALL"
      ? claims
      : claims.filter((c) => c.verdict === filterVerdict);

  const formattedDate = report.analyzed_at
    ? new Date(report.analyzed_at).toLocaleString()
    : "Just now";

  const handleExportJson = () => {
    const blob = new Blob([JSON.stringify(report, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `truthguard-report-${report.analysis_id?.slice(0, 8) || "export"}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-8">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          {onBackToHistory && (
            <button
              type="button"
              onClick={onBackToHistory}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800/80 hover:bg-slate-800 text-slate-200 text-xs font-medium border border-slate-700 transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Back to History
            </button>
          )}
          <button
            type="button"
            onClick={onAnalyzeNew}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 text-xs font-semibold border border-cyan-500/35 transition-colors"
          >
            Analyze Another Article
          </button>
        </div>

        <button
          type="button"
          onClick={handleExportJson}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-navy-800 hover:bg-navy-700 text-slate-200 text-xs font-medium border border-slate-700 transition-colors"
        >
          <Download className="w-3.5 h-3.5 text-cyan-400" />
          Export Report JSON
        </button>
      </div>

      {/* Overall Assessment Card */}
      <section className="glass-card rounded-2xl border border-slate-800/90 p-6 sm:p-8 space-y-6 shadow-2xl">
        <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-5">
          <div className="space-y-3 max-w-4xl">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="text-xs font-mono uppercase tracking-wider px-2.5 py-1 rounded bg-cyan-500/10 text-cyan-300 border border-cyan-500/30">
                Fact-Check Report
              </span>
              <VerdictBadge verdict={summary.overall_verdict} size="lg" />
            </div>

            <h1 className="text-2xl sm:text-3xl font-bold text-white leading-tight">
              {report.article_title}
            </h1>

            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400 font-mono">
              <span className="inline-flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-cyan-400" />
                {formattedDate}
              </span>
              {report.source_url && (
                <a
                  href={report.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-cyan-300 hover:text-cyan-200 underline decoration-cyan-500/30"
                >
                  <Globe className="w-3.5 h-3.5" />
                  {report.source_domain || report.source_url}
                  <ExternalLink className="w-3 h-3" />
                </a>
              )}
              {report.model_used && (
                <span>
                  Model: {report.ai_provider ? `${report.ai_provider} / ` : ""}
                  {report.model_used}
                </span>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-1 gap-3 shrink-0 lg:w-60">
            <div className="p-3.5 rounded-xl bg-navy-950/80 border border-slate-800">
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <Layers className="w-3.5 h-3.5 text-cyan-400" />
                Total Claims Analyzed
              </div>
              <p className="text-2xl font-mono font-bold text-white mt-1">
                {summary.total_claims ?? claims.length}
              </p>
            </div>
            <div className="p-3.5 rounded-xl bg-navy-950/80 border border-slate-800">
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                External Sources
              </div>
              <p className="text-lg font-mono font-bold text-white mt-1">
                {summary.unique_sources_consulted ?? 0}{" "}
                <span className="text-xs font-normal text-cyan-300">
                  ({summary.tier_1_sources_consulted ?? 0} Tier-1)
                </span>
              </p>
            </div>
          </div>
        </div>

        {/* Executive Summary */}
        <div className="p-4 sm:p-5 rounded-xl bg-navy-950/75 border border-slate-800 space-y-1.5">
          <p className="text-xs font-mono uppercase tracking-wider text-cyan-400">
            Overall Assessment
          </p>
          <p className="text-sm sm:text-base text-slate-200 leading-relaxed">
            {summary.overall_assessment}
          </p>
        </div>

        {/* Verdict Breakdown Counters */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          {STAT_CARDS.map((card) => (
            <button
              key={card.key}
              type="button"
              onClick={() =>
                setFilterVerdict((prev) => (prev === card.key ? "ALL" : card.key))
              }
              className={`text-left p-4 rounded-xl border transition-all ${card.color} ${
                filterVerdict === card.key
                  ? "ring-2 ring-cyan-400 scale-[1.01]"
                  : "hover:opacity-90"
              }`}
            >
              <p className="text-xs font-semibold uppercase tracking-wide opacity-90">
                {card.label}
              </p>
              <p className="text-2xl font-mono font-bold mt-1">
                {counts[card.key] ?? 0}
              </p>
            </button>
          ))}
        </div>
      </section>

      {/* Claim Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-bold text-white">
          Individual Claim Breakdown ({filteredClaims.length})
        </h2>
        <div className="flex flex-wrap items-center gap-1.5">
          {["ALL", "SUPPORTED", "FALSE", "MISLEADING", "OUTDATED", "UNVERIFIED"].map(
            (v) => (
              <button
                key={v}
                type="button"
                onClick={() => setFilterVerdict(v)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${
                  filterVerdict === v
                    ? "bg-cyan-500/20 text-cyan-300 border-cyan-500/40"
                    : "bg-navy-900/70 text-slate-400 border-slate-800 hover:text-white"
                }`}
              >
                {v === "ALL" ? `All (${claims.length})` : v}
              </button>
            )
          )}
        </div>
      </div>

      {/* Claims List */}
      {filteredClaims.length === 0 ? (
        <div className="glass-card rounded-2xl border border-slate-800 p-10 text-center text-slate-400">
          No claims match the selected filter.
        </div>
      ) : (
        <div className="space-y-5">
          {filteredClaims.map((claim) => (
            <ClaimCard key={claim.claim_index} claim={claim} />
          ))}
        </div>
      )}

      {/* Mandatory Disclaimer */}
      <div className="flex items-start gap-3 p-4 rounded-xl bg-slate-900/80 border border-slate-800 text-xs text-slate-300 leading-relaxed">
        <ShieldAlert className="w-5 h-5 text-cyan-400 shrink-0 mt-0.5" />
        <p>{report.disclaimer}</p>
      </div>
    </div>
  );
}
