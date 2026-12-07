
import React, { useEffect, useState } from "react";

import { checkHealth } from "./services/api";

import Navbar from "./components/Navbar";
import HomePage from "./components/HomePage";
import AnalyzePage from "./components/AnalyzePage";
import ResultsDashboard from "./components/ResultsDashboard";
import HistoryPage from "./components/HistoryPage";
import Footer from "./components/Footer";

export default function App() {
  const [activePage, setActivePage] = useState("home");

  const [activeReport, setActiveReport] = useState(null);

  const [openedFromHistory, setOpenedFromHistory] = useState(false);

  const [health, setHealth] = useState(null);

  // Check backend connection and retry every 30 seconds
  useEffect(() => {
    let mounted = true;

    const verifyBackend = async () => {
      try {
        const data = await checkHealth();

        if (mounted) {
          setHealth(data);
          console.log("TruthGuard backend connected:", data);
        }
      } catch (error) {
        console.error("TruthGuard backend connection failed:", error);

        if (mounted) {
          setHealth({
            status: "offline",
            error: error.message,
          });
        }
      }
    };

    // Initial backend connection check
    verifyBackend();

    // Automatically retry every 30 seconds
    const interval = setInterval(() => {
      verifyBackend();
    }, 30000);

    return () => {
      mounted = false;
      clearInterval(interval);
    };
  }, []);

  // Navigation
  const navigateTo = (page) => {
    setActivePage(page);

    window.scrollTo({
      top: 0,
      behavior: "smooth",
    });
  };

  // Handle completed article analysis
  const handleAnalysisComplete = (report) => {
    setActiveReport(report);
    setOpenedFromHistory(false);
    navigateTo("results");
  };

  // Open an existing history report
  const handleOpenHistoryReport = (report) => {
    setActiveReport(report);
    setOpenedFromHistory(true);
    navigateTo("results");
  };

  return (
    <div className="min-h-screen flex flex-col">

      {/* Navigation bar */}
      <Navbar
        activePage={activePage}
        onNavigate={navigateTo}
        health={health}
      />

      {/* Main content */}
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
              openedFromHistory
                ? () => navigateTo("history")
                : null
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

      {/* Footer */}
      <Footer />

    </div>
  );
}
