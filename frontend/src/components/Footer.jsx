import React from "react";
import { ShieldAlert } from "lucide-react";
import { TruthGuardLogo } from "./Navbar";

export default function Footer() {
  return (
    <footer className="border-t border-slate-800/80 bg-navy-950/90 mt-16">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <TruthGuardLogo />
          <p className="text-xs text-slate-400 font-mono">
            Powered by NVIDIA Nemotron (OpenRouter / NIM) &amp; Live Web Evidence Verification
          </p>
        </div>

        <div className="flex items-start gap-3 p-3.5 rounded-xl bg-slate-900/70 border border-slate-800 text-xs text-slate-400 leading-relaxed">
          <ShieldAlert className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
          <p>
            <strong className="text-slate-200">Verification Disclaimer:</strong>{" "}
            TruthGuard AI provides automated evidence-assisted analysis and clearly separates
            retrieved external sources from AI-generated reasoning. AI assessments may contain
            errors or incomplete context and should not replace human editorial verification.
          </p>
        </div>
      </div>
    </footer>
  );
}
