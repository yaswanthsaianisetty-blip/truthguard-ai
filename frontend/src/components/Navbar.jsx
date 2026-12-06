import React from "react";
import { History, Home, SearchCheck, ShieldCheck } from "lucide-react";

export function TruthGuardLogo({ compact = false }) {
  return (
    <div className="flex items-center gap-2.5 select-none">
      <div className="relative flex items-center justify-center w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-500/20 to-blue-600/30 border border-cyan-400/40 shadow-[0_0_20px_rgba(6,182,212,0.2)]">
        <ShieldCheck className="w-5 h-5 text-cyan-300" />
        <span className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-cyan-400 animate-pulse" />
      </div>
      {!compact && (
        <div className="leading-tight">
          <span className="font-bold text-lg tracking-tight text-white">
            TruthGuard <span className="text-cyan-400">AI</span>
          </span>
          <span className="block text-[10px] font-mono uppercase tracking-widest text-slate-400">
            Misinformation Defense
          </span>
        </div>
      )}
    </div>
  );
}

export default function Navbar({ activePage, onNavigate, health }) {
  const navItems = [
    { id: "home", label: "Home", icon: Home },
    { id: "analyze", label: "Verify Article", icon: SearchCheck },
    { id: "history", label: "History", icon: History },
  ];

  const aiReady = Boolean(health?.ai_configured ?? health?.nvidia_configured);
  const systemReady =
    health?.status === "ok" && aiReady && health?.search_configured;

  return (
    <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-navy-950/85 backdrop-blur-xl">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <button
          type="button"
          onClick={() => onNavigate("home")}
          className="focus:outline-none group"
        >
          <TruthGuardLogo />
        </button>

        <nav className="flex items-center gap-1 sm:gap-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive =
              activePage === item.id ||
              (activePage === "results" && item.id === "analyze");
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                className={`flex items-center gap-2 px-3 sm:px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
                  isActive
                    ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/35 shadow-[0_0_15px_rgba(6,182,212,0.12)]"
                    : "text-slate-300 hover:text-white hover:bg-slate-800/60 border border-transparent"
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="hidden md:flex items-center gap-2.5">
          <div
            title={
              health
                ? `Backend: ${health.status} | AI (${
                    health.ai_provider || "openrouter"
                  }): ${aiReady ? "Ready" : "Key Missing"} | Search: ${
                    health.search_configured ? "Ready" : "Key Missing"
                  }`
                : "Checking backend status..."
            }
            className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-mono border ${
              systemReady
                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                : health?.status === "ok"
                  ? "bg-amber-500/10 border-amber-500/30 text-amber-300"
                  : "bg-slate-800/80 border-slate-700 text-slate-400"
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                systemReady
                  ? "bg-emerald-400 animate-pulse"
                  : health?.status === "ok"
                    ? "bg-amber-400"
                    : "bg-slate-500"
              }`}
            />
            <span>
              {systemReady
                ? "Agent Online"
                : health?.status === "ok"
                  ? "API Keys Needed"
                  : "Connecting..."}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
