import React from "react";
import {
  ArrowRight,
  BrainCircuit,
  Clock,
  Database,
  FileSearch,
  Globe,
  History,
  ListChecks,
  Lock,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import VerdictBadge from "./VerdictBadge";

const FEATURES = [
  {
    title: "Automated Claim Decomposition",
    description:
      "NVIDIA Nemotron isolates concrete, verifiable factual assertions and filters out subjective opinions and rhetoric.",
    Icon: ListChecks,
    accent: "text-cyan-400 bg-cyan-500/10 border-cyan-500/30",
  },
  {
    title: "Live Web Evidence Search",
    description:
      "Queries real-time web search across official agencies, academic research, wire services, and primary records.",
    Icon: Globe,
    accent: "text-blue-400 bg-blue-500/10 border-blue-500/30",
  },
  {
    title: "Source Credibility Tiering",
    description:
      "Classifies evidence by domain authority and checks source independence before generating a verdict.",
    Icon: ShieldCheck,
    accent: "text-emerald-400 bg-emerald-500/10 border-emerald-500/30",
  },
  {
    title: "Zero Citation Fabrication",
    description:
      "Strict backend citation validation ensures every linked source and date comes directly from retrieved evidence.",
    Icon: Lock,
    accent: "text-purple-400 bg-purple-500/10 border-purple-500/30",
  },
  {
    title: "Context & Staleness Detection",
    description:
      "Distinguishes outright falsehoods from missing context (Misleading) and superseded facts (Outdated).",
    Icon: Clock,
    accent: "text-amber-400 bg-amber-500/10 border-amber-500/30",
  },
  {
    title: "Persistent Audit History",
    description:
      "Every verification report, claim verdict, and evidence URL is saved in SQLite for instant review.",
    Icon: Database,
    accent: "text-sky-400 bg-sky-500/10 border-sky-500/30",
  },
];

const HOW_IT_WORKS = [
  {
    step: "01",
    title: "Input & Extraction",
    detail:
      "Paste raw text or submit an article URL. Readable text is safely extracted with private-network SSRF protection.",
    Icon: FileSearch,
  },
  {
    step: "02",
    title: "Claim Extraction Agent",
    detail:
      "NVIDIA Nemotron separates compound statements into individual fact-checkable claims and generates search queries.",
    Icon: ListChecks,
  },
  {
    step: "03",
    title: "Web Research & Comparison",
    detail:
      "Tavily web search collects supporting and contradicting sources with publication dates and credibility tiers.",
    Icon: Globe,
  },
  {
    step: "04",
    title: "Nemotron Reasoning & Report",
    detail:
      "Each claim is evaluated against verified evidence to produce a structured verdict dashboard—never forcing weak verdicts.",
    Icon: BrainCircuit,
  },
];

export default function HomePage({ onGetStarted, onOpenHistory }) {
  return (
    <div className="space-y-24 pb-12">
      {/* Hero Section */}
      <section className="relative pt-14 pb-10 sm:pt-20 sm:pb-16 overflow-hidden">
        <div className="absolute inset-0 cyber-grid opacity-45 pointer-events-none" />
        <div className="relative max-w-5xl mx-auto px-4 sm:px-6 text-center space-y-8">
          <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-xs font-mono tracking-wide">
            <Sparkles className="w-3.5 h-3.5" />
            AI-POWERED FACT-CHECKING AGENT · NVIDIA NEMOTRON + LIVE WEB SEARCH
          </div>

          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-white leading-[1.1]">
            Don&apos;t Believe Everything You Read.{" "}
            <span className="bg-gradient-to-r from-cyan-300 via-sky-400 to-blue-500 bg-clip-text text-transparent">
              Verify It.
            </span>
          </h1>

          <p className="max-w-2xl mx-auto text-base sm:text-lg text-slate-300 leading-relaxed">
            TruthGuard AI is an intelligent misinformation detection platform that
            extracts factual claims from news articles and online content, searches
            trusted web sources for live evidence, and uses NVIDIA Nemotron to
            deliver transparent, source-backed verification reports.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 pt-2">
            <button
              type="button"
              onClick={onGetStarted}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2.5 px-7 py-3.5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-white font-semibold shadow-[0_0_30px_rgba(6,182,212,0.35)] transition-all duration-200 hover:-translate-y-0.5"
            >
              Get Started
              <ArrowRight className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={onOpenHistory}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-navy-800/80 hover:bg-navy-700/80 text-slate-200 border border-slate-700 hover:border-cyan-500/40 font-medium transition-all duration-200"
            >
              <History className="w-4 h-4 text-cyan-400" />
              View Analysis History
            </button>
          </div>

          {/* Verdict Taxonomy Strip */}
          <div className="pt-8">
            <p className="text-xs font-mono uppercase tracking-widest text-slate-400 mb-3">
              Five-Tier Evidence Verdict Taxonomy
            </p>
            <div className="flex flex-wrap items-center justify-center gap-2.5">
              <VerdictBadge verdict="SUPPORTED" />
              <VerdictBadge verdict="FALSE" />
              <VerdictBadge verdict="MISLEADING" />
              <VerdictBadge verdict="OUTDATED" />
              <VerdictBadge verdict="UNVERIFIED" />
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        <div className="text-center max-w-2xl mx-auto space-y-3">
          <span className="text-xs font-mono uppercase tracking-widest text-cyan-400">
            Platform Capabilities
          </span>
          <h2 className="text-3xl font-bold text-white">
            Built for Rigorous, Auditable Fact-Checking
          </h2>
          <p className="text-slate-400 text-sm sm:text-base">
            Every verdict separates verified external sources from AI reasoning and
            never invents citations when evidence is absent.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURES.map((feat) => {
            const Icon = feat.Icon;
            return (
              <div
                key={feat.title}
                className="glass-card rounded-2xl border border-slate-800/90 hover:border-cyan-500/40 p-6 transition-all duration-300 hover:-translate-y-1"
              >
                <div
                  className={`w-11 h-11 rounded-xl border flex items-center justify-center mb-4 ${feat.accent}`}
                >
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="text-lg font-semibold text-white mb-2">
                  {feat.title}
                </h3>
                <p className="text-sm text-slate-400 leading-relaxed">
                  {feat.description}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* How It Works Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        <div className="text-center max-w-2xl mx-auto space-y-3">
          <span className="text-xs font-mono uppercase tracking-widest text-cyan-400">
            Agent Architecture
          </span>
          <h2 className="text-3xl font-bold text-white">How TruthGuard AI Works</h2>
          <p className="text-slate-400 text-sm sm:text-base">
            A modular multi-agent pipeline transforms raw articles into structured,
            source-verified intelligence reports.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {HOW_IT_WORKS.map((item) => {
            const Icon = item.Icon;
            return (
              <div
                key={item.step}
                className="relative glass-card rounded-2xl border border-slate-800/90 p-6 space-y-4"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono font-bold px-2.5 py-1 rounded-md bg-cyan-500/10 text-cyan-300 border border-cyan-500/30">
                    STEP {item.step}
                  </span>
                  <Icon className="w-5 h-5 text-cyan-400" />
                </div>
                <h3 className="text-base font-semibold text-white">
                  {item.title}
                </h3>
                <p className="text-sm text-slate-400 leading-relaxed">
                  {item.detail}
                </p>
              </div>
            );
          })}
        </div>

        <div className="text-center pt-2">
          <button
            type="button"
            onClick={onGetStarted}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 border border-cyan-500/40 font-semibold transition-all"
          >
            Launch Article Analyzer
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      </section>
    </div>
  );
}
