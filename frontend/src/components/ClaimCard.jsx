import React, { useState } from "react";
import {
  AlertTriangle,
  Bot,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  ExternalLink,
  Info,
  Shield,
  XCircle,
} from "lucide-react";
import VerdictBadge, { VERDICT_META } from "./VerdictBadge";

function CredibilityPill({ tier, label }) {
  const styles =
    tier === "tier_1"
      ? "bg-cyan-500/15 text-cyan-300 border-cyan-500/35"
      : tier === "tier_2"
        ? "bg-blue-500/15 text-blue-300 border-blue-500/35"
        : "bg-slate-800 text-slate-300 border-slate-700";

  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium border ${styles}`}
    >
      <Shield className="w-3 h-3" />
      {label || "Web Source"}
    </span>
  );
}

function EvidenceList({ title, items, variant }) {
  if (!items || items.length === 0) return null;

  const headerStyles =
    variant === "supporting"
      ? {
          color: "text-emerald-300",
          border: "border-emerald-500/25 bg-emerald-500/5",
          Icon: CheckCircle2,
        }
      : variant === "contradicting"
        ? {
            color: "text-rose-300",
            border: "border-rose-500/25 bg-rose-500/5",
            Icon: XCircle,
          }
        : {
            color: "text-slate-300",
            border: "border-slate-700/80 bg-slate-900/40",
            Icon: Info,
          };

  const HeaderIcon = headerStyles.Icon;

  return (
    <div className={`rounded-xl border p-4 space-y-3 ${headerStyles.border}`}>
      <div className={`flex items-center gap-2 text-xs font-semibold uppercase tracking-wider ${headerStyles.color}`}>
        <HeaderIcon className="w-4 h-4" />
        <span>
          {title} ({items.length})
        </span>
      </div>

      <div className="space-y-2.5">
        {items.map((ev, idx) => (
          <div
            key={`${ev.source_id || idx}-${ev.url}`}
            className="p-3 rounded-lg bg-navy-950/80 border border-slate-800/90 space-y-2"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <a
                href={ev.url}
                target="_blank"
                rel="noopener noreferrer"
                className="group inline-flex items-start gap-1.5 text-sm font-medium text-cyan-300 hover:text-cyan-200 transition-colors"
              >
                <span className="font-mono text-xs px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 shrink-0">
                  {ev.source_id || `S${idx + 1}`}
                </span>
                <span className="underline decoration-cyan-500/30 group-hover:decoration-cyan-300">
                  {ev.title || ev.domain}
                </span>
                <ExternalLink className="w-3.5 h-3.5 shrink-0 mt-1 opacity-75" />
              </a>

              <CredibilityPill
                tier={ev.credibility_tier}
                label={ev.credibility_label}
              />
            </div>

            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400 font-mono">
              <span>{ev.domain}</span>
              <span className="inline-flex items-center gap-1">
                <Calendar className="w-3 h-3 text-slate-500" />
                {ev.published_date || "Date unavailable"}
              </span>
            </div>

            {ev.snippet && (
              <p className="text-xs text-slate-300 leading-relaxed border-l-2 border-slate-700 pl-3">
                {ev.snippet}
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export default function ClaimCard({ claim }) {
  const [expanded, setExpanded] = useState(true);
  const meta = VERDICT_META[claim.verdict] || VERDICT_META.UNVERIFIED;

  const hasSupporting = (claim.supporting_evidence || []).length > 0;
  const hasContradicting = (claim.contradicting_evidence || []).length > 0;
  const hasNeutral = (claim.neutral_evidence || []).length > 0;
  const hasAnyEvidence = hasSupporting || hasContradicting || hasNeutral;

  return (
    <article
      className={`glass-card rounded-2xl border border-slate-800/90 border-l-4 ${meta.borderAccent} p-5 sm:p-6 space-y-5 transition-all`}
    >
      {/* Header Row */}
      <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
        <div className="space-y-2 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
              CLAIM #{claim.claim_index}
            </span>
            {claim.category && (
              <span className="text-xs font-medium px-2.5 py-0.5 rounded-full bg-blue-500/10 text-blue-300 border border-blue-500/25">
                {claim.category}
              </span>
            )}
            <VerdictBadge verdict={claim.verdict} />
          </div>

          <h3 className="text-base sm:text-lg font-semibold text-white leading-snug">
            &ldquo;{claim.claim_text}&rdquo;
          </h3>
        </div>

        {/* Justified Confidence / Evidence Strength */}
        <div className="lg:w-64 shrink-0 rounded-xl bg-navy-950/80 border border-slate-800 p-3.5 space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-400 font-medium">Evidence Strength</span>
            {claim.confidence_score !== null &&
            claim.confidence_score !== undefined ? (
              <span className="font-mono font-bold text-cyan-300">
                {claim.confidence_score}%
              </span>
            ) : (
              <span className="font-mono text-slate-400">Omitted</span>
            )}
          </div>

          {claim.confidence_score !== null &&
            claim.confidence_score !== undefined && (
              <div className="w-full h-1.5 bg-slate-800 rounded-full overflow-hidden">
                <div
                  className={`h-full ${meta.barClass}`}
                  style={{ width: `${claim.confidence_score}%` }}
                />
              </div>
            )}

          <p className="text-[11px] text-slate-400 leading-snug">
            {claim.confidence_level ? (
              <strong className="text-slate-200">{claim.confidence_level}: </strong>
            ) : null}
            {claim.confidence_justification}
          </p>
        </div>
      </div>

      {/* AI Explanation */}
      <div className="rounded-xl bg-navy-950/60 border border-slate-800/90 p-4 space-y-2">
        <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-cyan-400">
          <Bot className="w-3.5 h-3.5" />
          AI Evidence Analysis (NVIDIA Nemotron)
        </div>
        <p className="text-sm text-slate-200 leading-relaxed">
          {claim.explanation}
        </p>

        {claim.missing_context && (
          <div className="flex items-start gap-2 mt-2 p-2.5 rounded-lg bg-orange-500/10 border border-orange-500/30 text-xs text-orange-200">
            <AlertTriangle className="w-4 h-4 text-orange-400 shrink-0 mt-0.5" />
            <div>
              <strong className="text-orange-300">Missing Context: </strong>
              {claim.missing_context}
            </div>
          </div>
        )}

        {claim.outdated_note && (
          <div className="flex items-start gap-2 mt-2 p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-xs text-amber-200">
            <Clock className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
            <div>
              <strong className="text-amber-300">Recency Update: </strong>
              {claim.outdated_note}
            </div>
          </div>
        )}
      </div>

      {/* Evidence Toggle & Panels */}
      <div>
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-cyan-300 hover:text-cyan-200 transition-colors"
        >
          {expanded ? (
            <>
              <ChevronUp className="w-4 h-4" />
              Hide Retrieved Sources
            </>
          ) : (
            <>
              <ChevronDown className="w-4 h-4" />
              Show Retrieved Sources
            </>
          )}
        </button>

        {expanded && (
          <div className="mt-3 space-y-3">
            {hasAnyEvidence ? (
              <>
                <EvidenceList
                  title="Supporting Evidence"
                  items={claim.supporting_evidence}
                  variant="supporting"
                />
                <EvidenceList
                  title="Contradicting / Refuting Evidence"
                  items={claim.contradicting_evidence}
                  variant="contradicting"
                />
                <EvidenceList
                  title="Additional Contextual Sources"
                  items={claim.neutral_evidence}
                  variant="neutral"
                />
              </>
            ) : (
              <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 text-xs text-slate-400">
                No external web sources were returned for this claim. Verdict is kept
                as UNVERIFIED to avoid unsupported assumptions.
              </div>
            )}
          </div>
        )}
      </div>
    </article>
  );
}
