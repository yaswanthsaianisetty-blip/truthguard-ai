import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  HelpCircle,
  XCircle,
} from "lucide-react";

export const VERDICT_META = {
  SUPPORTED: {
    label: "SUPPORTED",
    description: "Reliable evidence supports this claim.",
    badgeClass:
      "bg-emerald-500/15 text-emerald-300 border-emerald-500/40 ring-1 ring-emerald-500/20",
    borderAccent: "border-l-emerald-500",
    textClass: "text-emerald-400",
    barClass: "bg-emerald-500",
    Icon: CheckCircle2,
  },
  FALSE: {
    label: "FALSE",
    description: "Reliable evidence directly contradicts this claim.",
    badgeClass:
      "bg-rose-500/15 text-rose-300 border-rose-500/40 ring-1 ring-rose-500/20",
    borderAccent: "border-l-rose-500",
    textClass: "text-rose-400",
    barClass: "bg-rose-500",
    Icon: XCircle,
  },
  MISLEADING: {
    label: "MISLEADING",
    description: "Presents partial information without crucial context.",
    badgeClass:
      "bg-orange-500/15 text-orange-300 border-orange-500/40 ring-1 ring-orange-500/20",
    borderAccent: "border-l-orange-500",
    textClass: "text-orange-400",
    barClass: "bg-orange-500",
    Icon: AlertTriangle,
  },
  OUTDATED: {
    label: "OUTDATED",
    description: "Previously accurate, but superseded by newer evidence.",
    badgeClass:
      "bg-amber-500/15 text-amber-300 border-amber-500/40 ring-1 ring-amber-500/20",
    borderAccent: "border-l-amber-500",
    textClass: "text-amber-400",
    barClass: "bg-amber-500",
    Icon: Clock,
  },
  UNVERIFIED: {
    label: "UNVERIFIED",
    description: "Available retrieved evidence is insufficient to confirm or refute.",
    badgeClass:
      "bg-slate-500/20 text-slate-300 border-slate-500/40 ring-1 ring-slate-500/20",
    borderAccent: "border-l-slate-500",
    textClass: "text-slate-400",
    barClass: "bg-slate-500",
    Icon: HelpCircle,
  },
};

export default function VerdictBadge({ verdict, size = "md" }) {
  const meta = VERDICT_META[verdict] || VERDICT_META.UNVERIFIED;
  const Icon = meta.Icon;
  const sizeClasses =
    size === "lg"
      ? "px-3.5 py-1.5 text-sm gap-2"
      : size === "sm"
        ? "px-2 py-0.5 text-[11px] gap-1"
        : "px-2.5 py-1 text-xs gap-1.5";

  return (
    <span
      className={`inline-flex items-center font-semibold tracking-wide rounded-full border ${meta.badgeClass} ${sizeClasses}`}
    >
      <Icon className={size === "lg" ? "w-4 h-4" : "w-3.5 h-3.5"} />
      {meta.label}
    </span>
  );
}
