
import React from "react";
import {
  History,
  Home,
  SearchCheck,
  ShieldCheck,
} from "lucide-react";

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
            TruthGuard{" "}
            <span className="text-cyan-400">AI</span>
          </span>

          <span className="block text-[10px] font-mono uppercase tracking-widest text-slate-400">
            Misinformation Defense
          </span>
        </div>
      )}
    </div>
  );
}

export default function Navbar({
  activePage,
  onNavigate,
  health,
}) {
  const navItems = [
    { id: "home", label: "Home", icon: Home },
    { id: "analyze", label: "Verify Article", icon: SearchCheck },
    { id: "history", label: "History", icon: History },
  ];

  // Check backend connection separately from AI/search readiness
  const backendConnected = health?.status === "ok";

  const backendDisconnected =
    health?.status === "offline";

  const aiReady = Boolean(
    health?.ai_configured ?? health?.nvidia_configured
  );

  const searchReady = Boolean(
    health?.search_configured
  );

  // Backend status controls the main connection indicator
  const connectionLabel = !health
    ? "Connecting..."
    : backendConnected
      ? "Connected"
      : "Disconnected";

  const connectionColor = !health
    ? "bg-slate-800/80 border-slate-700 text-slate-400"
    : backendConnected
      ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
      : "bg-red-500/10 border-red-500/30 text-red-300";

  const dotColor = !health
    ? "bg-slate-500"
    : backendConnected
      ? "bg-emerald-400"
      : "bg-red-400";

  const statusDetails = health
    ? `Backend: ${health.status} | AI: ${
        aiReady ? "Ready" : "Not configured"
      } | Search: ${
        searchReady ? "Ready" : "Not configured"
      }`
    : "Checking backend connection...";

  return (
    <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-navy-950/85 backdrop-blur-xl">

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">

        {/* Logo */}
        <button
          type="button"
          onClick={() => onNavigate("home")}
          className="focus:outline-none group"
        >
          <TruthGuardLogo />
        </button>

        {/* Navigation */}
        <nav className="flex items-center gap-1 sm:gap-2">

          {navItems.map((item) => {
            const Icon = item.icon;

            const isActive =
              activePage === item.id ||
              (activePage === "results" &&
                item.id === "analyze");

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

        {/* Backend Connection Status */}
        <div className="hidden md:flex items-center gap-2.5">

          <div
            title={statusDetails}
            aria-live="polite"
            role="status"
            className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-mono border ${connectionColor}`}
          >

            <span
              className={`w-2 h-2 rounded-full ${dotColor} ${
                backendConnected ? "animate-pulse" : ""
              }`}
            />

            <span>{connectionLabel}</span>

          </div>

        </div>

      </div>
    </header>
  );
}
