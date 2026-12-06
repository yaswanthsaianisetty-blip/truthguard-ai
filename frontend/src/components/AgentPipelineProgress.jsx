import React from "react";
import {
  BrainCircuit,
  CheckCircle2,
  FileSearch,
  FileText,
  Globe,
  ListChecks,
  Loader2,
  ShieldCheck,
} from "lucide-react";

const PIPELINE_STAGES = [
  {
    id: "input_processing",
    title: "Input Processing",
    subtitle: "Validating & extracting readable text",
    Icon: FileText,
  },
  {
    id: "claim_extraction",
    title: "Claim Extraction Agent",
    subtitle: "Separating checkable facts from opinions",
    Icon: ListChecks,
  },
  {
    id: "web_research",
    title: "Web Research Agent",
    subtitle: "Querying reliable web & primary sources",
    Icon: Globe,
  },
  {
    id: "evidence_verification",
    title: "Evidence Verification",
    subtitle: "Checking credibility, diversity & dates",
    Icon: ShieldCheck,
  },
  {
    id: "ai_analysis",
    title: "NVIDIA Nemotron Reasoning",
    subtitle: "Evaluating each claim against evidence",
    Icon: BrainCircuit,
  },
  {
    id: "final_report",
    title: "Final Report",
    subtitle: "Compiling structured verdict dashboard",
    Icon: FileSearch,
  },
];

export default function AgentPipelineProgress({
  currentStage,
  completedStages,
  progressPct,
  statusMessage,
}) {
  return (
    <div className="glass-card rounded-2xl border border-cyan-500/30 p-6 shadow-[0_0_40px_rgba(6,182,212,0.08)] space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-cyan-300 text-xs font-mono uppercase tracking-wider">
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
            Autonomous Verification Agent Running
          </div>
          <h3 className="text-lg font-semibold text-white mt-1">
            {statusMessage || "Initializing verification pipeline..."}
          </h3>
        </div>
        <span className="text-2xl font-mono font-bold text-cyan-400">
          {progressPct}%
        </span>
      </div>

      {/* Progress Bar */}
      <div className="w-full h-2.5 bg-navy-950 rounded-full overflow-hidden border border-slate-800">
        <div
          className="h-full bg-gradient-to-r from-blue-500 via-cyan-400 to-emerald-400 transition-all duration-500 ease-out"
          style={{ width: `${Math.max(4, progressPct)}%` }}
        />
      </div>

      {/* Stage Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {PIPELINE_STAGES.map((stage, idx) => {
          const isDone = completedStages.includes(stage.id);
          const isCurrent = currentStage === stage.id && !isDone;
          const Icon = stage.Icon;

          return (
            <div
              key={stage.id}
              className={`flex items-start gap-3 p-3.5 rounded-xl border transition-all duration-300 ${
                isDone
                  ? "bg-emerald-500/10 border-emerald-500/35 text-emerald-100"
                  : isCurrent
                    ? "bg-cyan-500/15 border-cyan-400/50 text-white shadow-[0_0_20px_rgba(6,182,212,0.14)]"
                    : "bg-navy-950/60 border-slate-800/80 text-slate-400"
              }`}
            >
              <div
                className={`p-2 rounded-lg shrink-0 ${
                  isDone
                    ? "bg-emerald-500/20 text-emerald-300"
                    : isCurrent
                      ? "bg-cyan-500/20 text-cyan-300"
                      : "bg-slate-800/70 text-slate-500"
                }`}
              >
                {isDone ? (
                  <CheckCircle2 className="w-4 h-4" />
                ) : isCurrent ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Icon className="w-4 h-4" />
                )}
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-1.5">
                  <span className="text-[10px] font-mono opacity-60">
                    0{idx + 1}
                  </span>
                  <p className="text-sm font-semibold truncate">{stage.title}</p>
                </div>
                <p className="text-xs opacity-75 mt-0.5 leading-snug">
                  {stage.subtitle}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
