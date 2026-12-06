import React, { useEffect, useState } from "react";
import { checkHealth } from "./services/api";
import Navbar from "./components/Navbar";
import HomePage from "./components/HomePage";
import AnalyzePage from "./components/AnalyzePage";
import ResultsDashboard from "./components/ResultsDashboard";
import HistoryPage from "./components/HistoryPage";
import Footer from "./components/Footer";

export default function App() {
  const [activePage, setActivePage] = useState("home"); // "home" | "analyze" | "results" | "history"
  const [activeReport, setActiveReport] = useState(null);
  const [openedFromHistory, setOpenedFromHistory] = useState(false);
  const [health, setHealth] = useState(null);

  useEffect(() => {
    let mounted = true;
    checkHealth()
      .then((data) => {
        if (mounted) setHealth(data);
      })
      .catch(() => {
        if (mounted) setHealth({ status: "offline" });
      });
    return () => {
      mounted = false;
    };
  }, []);

  const navigateTo = (page) => {
    setActivePage(page);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleAnalysisComplete = (report) => {
    setActiveReport(report);
    setOpenedFromHistory(false);
    navigateTo("results");
  };

  const handleOpenHistoryReport = (report) => {
    setActiveReport(report);
    setOpenedFromHistory(true);
    navigateTo("results");
  };

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar
        activePage={activePage}
        onNavigate={navigateTo}
        health={health}
      />

      <main className="flex-1">
        {activePage === "home" && (
          <HomePage
            onGetStarted={() => navigateTo("analyze")}
            onOpenHistory={() => navigateTo("history")}
          />
        )}

        {activePage === "analyze" && (
          <AnalyzePage
            onAnalysisComplete={handleAnalysisComplete}
            health={health}
          />
        )}

        {activePage === "results" && (
          <ResultsDashboard
            report={activeReport}
            onAnalyzeNew={() => navigateTo("analyze")}
            onBackToHistory={
              openedFromHistory ? () => navigateTo("history") : null
            }
          />
        )}

        {activePage === "history" && (
          <HistoryPage
            onOpenReport={handleOpenHistoryReport}
            onStartAnalyze={() => navigateTo("analyze")}
          />
        )}
      </main>

      <Footer />
    </div>
  );
}
