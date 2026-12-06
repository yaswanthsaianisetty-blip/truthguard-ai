import React, { useState } from "react";
import {
  AlertCircle,
  BrainCircuit,
  CheckCircle2,
  FileText,
  Globe,
  Link as LinkIcon,
  Loader2,
  RotateCcw,
  SearchCheck,
  Sparkles,
} from "lucide-react";
import { analyzeArticleStream, fetchArticleContent } from "../services/api";
import AgentPipelineProgress from "./AgentPipelineProgress";

const PRESET_OPENROUTER_MODELS = [
  {
    value: "",
    label: "Use Backend Default (.env)",
  },
  {
    value: "nvidia/nemotron-3.5-lightning:free",
    label: "nvidia/nemotron-3.5-lightning:free (OpenRouter Free)",
  },
  {
    value: "nvidia/nemotron-3-ultra-550b-a55b:free",
    label: "nvidia/nemotron-3-ultra-550b-a55b:free (OpenRouter Free)",
  },
  {
    value: "nvidia/llama-3.3-nemotron-super-49b-v1.5",
    label: "nvidia/llama-3.3-nemotron-super-49b-v1.5",
  },
  {
    value: "__custom__",
    label: "Custom OpenRouter Model ID...",
  },
];

const STAGE_ORDER = [
  "input_processing",
  "claim_extraction",
  "web_research",
  "evidence_verification",
  "ai_analysis",
  "final_report",
];

export default function AnalyzePage({ onAnalysisComplete, health }) {
  const [inputMode, setInputMode] = useState("text"); // "text" | "url"
  const [articleUrl, setArticleUrl] = useState("");
  const [articleTitle, setArticleTitle] = useState("");
  const [articleText, setArticleText] = useState("");
  const [selectedModelOption, setSelectedModelOption] = useState("");
  const [customModelId, setCustomModelId] = useState("");
  const [extractedMeta, setExtractedMeta] = useState(null);

  const [isFetching, setIsFetching] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Live agent progress state
  const [currentStage, setCurrentStage] = useState("input_processing");
  const [completedStages, setCompletedStages] = useState([]);
  const [progressPct, setProgressPct] = useState(0);
  const [statusMessage, setStatusMessage] = useState("");

  const wordCount = articleText.trim()
    ? articleText.trim().split(/\s+/).length
    : 0;

  const handleClear = () => {
    setArticleUrl("");
    setArticleTitle("");
    setArticleText("");
    setExtractedMeta(null);
    setErrorMsg("");
    setSuccessMsg("");
  };

  const handleFetchArticle = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setSuccessMsg("");

    const trimmedUrl = articleUrl.trim();
    if (!trimmedUrl) {
      setErrorMsg("Please enter a valid http:// or https:// article URL.");
      return;
    }

    setIsFetching(true);
    try {
      const data = await fetchArticleContent(trimmedUrl);
      setArticleTitle(data.title || "");
      setArticleText(data.text || "");
      setExtractedMeta({
        domain: data.domain,
        publishedDate: data.published_date,
        wordCount: data.word_count,
        truncated: data.truncated,
        sourceUrl: data.source_url,
      });
      setSuccessMsg(
        `Extracted ${data.word_count} words from ${data.domain}. Review or edit the content below before running verification.`
      );
    } catch (err) {
      setErrorMsg(err.message || "Failed to fetch article content.");
    } finally {
      setIsFetching(false);
    }
  };

  const handleAnalyze = async (e) => {
    e.preventDefault();
    setErrorMsg("");
    setSuccessMsg("");

    const trimmedText = articleText.trim();
    const trimmedUrl = articleUrl.trim();

    if (inputMode === "text" && trimmedText.length < 30) {
      setErrorMsg(
        "Please paste at least 30 characters of article content to fact-check."
      );
      return;
    }
    if (inputMode === "url" && !trimmedText && !trimmedUrl) {
      setErrorMsg(
        "Please enter an article URL and fetch it, or paste article text."
      );
      return;
    }

    setIsAnalyzing(true);
    setCurrentStage("input_processing");
    setCompletedStages([]);
    setProgressPct(5);
    setStatusMessage("Connecting to TruthGuard AI verification agent...");

    const chosenModel =
      selectedModelOption === "__custom__"
        ? customModelId.trim() || undefined
        : selectedModelOption || undefined;

    try {
      const report = await analyzeArticleStream(
        {
          text: trimmedText || undefined,
          url: trimmedUrl || undefined,
          title: articleTitle.trim() || undefined,
          model: chosenModel,
        },
        (event) => {
          setCurrentStage(event.stage);
          setProgressPct(event.progress || 0);
          setStatusMessage(event.message || "");

          if (event.status === "done") {
            setCompletedStages((prev) =>
              prev.includes(event.stage) ? prev : [...prev, event.stage]
            );
          } else {
            // Mark any earlier stages complete if an event skipped ahead
            const idx = STAGE_ORDER.indexOf(event.stage);
            if (idx > 0) {
              const prior = STAGE_ORDER.slice(0, idx);
              setCompletedStages((prev) =>
                Array.from(new Set([...prev, ...prior]))
              );
            }
          }
        }
      );

      setCompletedStages(STAGE_ORDER);
      setProgressPct(100);
      onAnalysisComplete(report);
    } catch (err) {
      setErrorMsg(err.message || "Fact-checking failed. Please try again.");
    } finally {
      setIsAnalyzing(false);
    }
  };

  const aiConfigured = Boolean(health?.ai_configured ?? health?.nvidia_configured);
  const missingKeysWarning =
    health &&
    health.status === "ok" &&
    (!aiConfigured || !health.search_configured);

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-10 space-y-8">
      {/* Header */}
      <div className="space-y-2">
        <div className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-cyan-400">
          <Sparkles className="w-3.5 h-3.5" />
          Article Verification Console
        </div>
        <h1 className="text-3xl font-bold text-white">
          Analyze News Content or Web Article
        </h1>
        <p className="text-slate-400 text-sm sm:text-base">
          Paste article text or extract content from a public URL. Edit or review
          the text, then launch the multi-agent verification workflow.
        </p>
      </div>

      {/* API Key Configuration Banner */}
      {missingKeysWarning && (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-amber-500/10 border border-amber-500/35 text-amber-200 text-sm">
          <AlertCircle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Backend API keys need configuration</p>
            <p className="text-xs text-amber-200/80 mt-1">
              {!aiConfigured &&
                `${
                  (health.ai_provider || "openrouter") === "openrouter"
                    ? "OPENROUTER_API_KEY"
                    : "NVIDIA_API_KEY"
                } is missing. `}
              {!health.search_configured && "TAVILY_API_KEY is missing. "}
              Configure them in your root <code className="font-mono">.env</code>{" "}
              file and restart the Flask server to run live AI + web verification.
            </p>
          </div>
        </div>
      )}

      {/* Error & Success Messages */}
      {errorMsg && (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-rose-500/10 border border-rose-500/40 text-rose-200 text-sm">
          <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="font-medium">{errorMsg}</p>
          </div>
        </div>
      )}

      {successMsg && !errorMsg && (
        <div className="flex items-start gap-3 p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/40 text-emerald-200 text-sm">
          <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="font-medium">{successMsg}</p>
          </div>
        </div>
      )}

      {/* Live Pipeline Progress */}
      {isAnalyzing && (
        <AgentPipelineProgress
          currentStage={currentStage}
          completedStages={completedStages}
          progressPct={progressPct}
          statusMessage={statusMessage}
        />
      )}

      {/* Input Card */}
      <div className="glass-card rounded-2xl border border-slate-800/90 p-6 sm:p-8 space-y-6 shadow-xl">
        {/* Method Switcher */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-5">
          <div className="inline-flex p-1 rounded-xl bg-navy-950 border border-slate-800">
            <button
              type="button"
              disabled={isAnalyzing}
              onClick={() => {
                setInputMode("text");
                setErrorMsg("");
              }}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                inputMode === "text"
                  ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
                  : "text-slate-400 hover:text-white border border-transparent"
              }`}
            >
              <FileText className="w-4 h-4" />
              Paste Article Text
            </button>

            <button
              type="button"
              disabled={isAnalyzing}
              onClick={() => {
                setInputMode("url");
                setErrorMsg("");
              }}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                inputMode === "url"
                  ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
                  : "text-slate-400 hover:text-white border border-transparent"
              }`}
            >
              <Globe className="w-4 h-4" />
              Enter Article URL
            </button>
          </div>

          <button
            type="button"
            disabled={isAnalyzing || isFetching}
            onClick={handleClear}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium text-slate-300 hover:text-white bg-slate-800/70 hover:bg-slate-800 border border-slate-700 transition-colors self-start sm:self-auto"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Clear Input
          </button>
        </div>

        {/* URL Fetch Section */}
        {inputMode === "url" && (
          <form onSubmit={handleFetchArticle} className="space-y-3">
            <label
              htmlFor="article-url"
              className="block text-sm font-medium text-slate-200"
            >
              Public Article URL
            </label>
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <LinkIcon className="w-4 h-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  id="article-url"
                  type="url"
                  value={articleUrl}
                  onChange={(e) => setArticleUrl(e.target.value)}
                  disabled={isFetching || isAnalyzing}
                  placeholder="https://www.reuters.com/world/..."
                  className="w-full pl-10 pr-4 py-3 rounded-xl bg-navy-950/90 border border-slate-700 focus:border-cyan-400 focus:ring-2 focus:ring-cyan-500/20 text-sm text-white placeholder-slate-500 outline-none transition-all"
                />
              </div>
              <button
                type="submit"
                disabled={isFetching || isAnalyzing}
                className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-sm font-semibold transition-all shrink-0"
              >
                {isFetching ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Fetching...
                  </>
                ) : (
                  <>
                    <Globe className="w-4 h-4" />
                    Fetch Article
                  </>
                )}
              </button>
            </div>
            <p className="text-xs text-slate-500">
              Protected against private-network and localhost requests. You can
              review and edit the extracted article below before analyzing.
            </p>
          </form>
        )}

        {/* Extracted Metadata Pill */}
        {extractedMeta && (
          <div className="flex flex-wrap items-center gap-3 px-4 py-2.5 rounded-xl bg-navy-950/80 border border-slate-800 text-xs text-slate-300">
            <span className="font-mono text-cyan-400">
              Source: {extractedMeta.domain}
            </span>
            {extractedMeta.publishedDate && (
              <span>Published: {extractedMeta.publishedDate}</span>
            )}
            <span>{extractedMeta.wordCount} words extracted</span>
            {extractedMeta.truncated && (
              <span className="text-amber-300">
                (Truncated to max length for analysis)
              </span>
            )}
          </div>
        )}

        {/* Article Title + Editable Body Form */}
        <form onSubmit={handleAnalyze} className="space-y-5">
          <div>
            <label
              htmlFor="article-title"
              className="block text-sm font-medium text-slate-200 mb-2"
            >
              Article Headline / Title{" "}
              <span className="text-slate-500 font-normal">(Optional)</span>
            </label>
            <input
              id="article-title"
              type="text"
              value={articleTitle}
              onChange={(e) => setArticleTitle(e.target.value)}
              disabled={isAnalyzing}
              placeholder="Enter or edit the article headline..."
              className="w-full px-4 py-2.5 rounded-xl bg-navy-950/90 border border-slate-700 focus:border-cyan-400 focus:ring-2 focus:ring-cyan-500/20 text-sm text-white placeholder-slate-500 outline-none transition-all"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <label
                htmlFor="article-text"
                className="block text-sm font-medium text-slate-200"
              >
                Article Content{" "}
                {inputMode === "url" && (
                  <span className="text-slate-400 font-normal">
                    (Editable preview — or click Analyze directly with URL)
                  </span>
                )}
              </label>
              <span className="text-xs font-mono text-slate-400">
                {wordCount} words · {articleText.length.toLocaleString()} chars
              </span>
            </div>
            <textarea
              id="article-text"
              rows={11}
              value={articleText}
              onChange={(e) => setArticleText(e.target.value)}
              disabled={isAnalyzing}
              placeholder={
                inputMode === "url"
                  ? "Click 'Fetch Article' above to extract readable text here for review, or paste text directly..."
                  : "Paste the news article, social media post, or statement you want TruthGuard AI to fact-check..."
              }
              className="w-full p-4 rounded-xl bg-navy-950/90 border border-slate-700 focus:border-cyan-400 focus:ring-2 focus:ring-cyan-500/20 text-sm text-slate-100 placeholder-slate-500 leading-relaxed outline-none transition-all resize-y"
            />
          </div>

          {/* AI Model Selector (OpenRouter / .env default) */}
          <div className="p-4 rounded-xl bg-navy-950/70 border border-slate-800 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <label
                htmlFor="model-select"
                className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-cyan-300"
              >
                <BrainCircuit className="w-4 h-4 text-cyan-400" />
                AI Model ({health?.ai_provider === "nvidia" ? "NVIDIA NIM" : "OpenRouter AI"})
              </label>
              {health?.model && (
                <span className="text-[11px] font-mono text-slate-400">
                  Backend default: <code className="text-slate-200">{health.model}</code>
                </span>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <select
                id="model-select"
                value={selectedModelOption}
                onChange={(e) => setSelectedModelOption(e.target.value)}
                disabled={isAnalyzing}
                className="w-full px-3.5 py-2.5 rounded-xl bg-navy-900 border border-slate-700 focus:border-cyan-400 text-xs sm:text-sm text-white outline-none"
              >
                {PRESET_OPENROUTER_MODELS.map((opt) => (
                  <option key={opt.value || "default"} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>

              {selectedModelOption === "__custom__" && (
                <input
                  type="text"
                  value={customModelId}
                  onChange={(e) => setCustomModelId(e.target.value)}
                  disabled={isAnalyzing}
                  placeholder="Paste OpenRouter model ID (e.g. nvidia/nemotron-3.5-lightning:free)"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-navy-900 border border-slate-700 focus:border-cyan-400 text-xs sm:text-sm font-mono text-white placeholder-slate-500 outline-none"
                />
              )}
            </div>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-2">
            <p className="text-xs text-slate-400">
              Verdicts:{" "}
              <span className="text-emerald-400">Supported</span>,{" "}
              <span className="text-rose-400">False</span>,{" "}
              <span className="text-orange-400">Misleading</span>,{" "}
              <span className="text-amber-400">Outdated</span>,{" "}
              <span className="text-slate-300">Unverified</span>.
            </p>

            <button
              type="submit"
              disabled={isAnalyzing || isFetching}
              className="inline-flex items-center justify-center gap-2.5 px-7 py-3.5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 disabled:opacity-50 text-white font-semibold shadow-[0_0_25px_rgba(6,182,212,0.3)] transition-all"
            >
              {isAnalyzing ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Verifying Claims...
                </>
              ) : (
                <>
                  <SearchCheck className="w-4 h-4" />
                  Analyze Content
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
