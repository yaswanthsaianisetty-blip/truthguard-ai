const API_BASE = (
  import.meta.env.VITE_API_BASE_URL ||
  "https://truthguard-ai-fr5g.onrender.com"
).replace(/\/+$/, "");

async function parseErrorResponse(response) {
  try {
    const data = await response.json();
    return data.error || `Request failed with status ${response.status}`;
  } catch {
    return `Request failed with status ${response.status}`;
  }
}

export async function checkHealth() {
  const res = await fetch(`${API_BASE}/api/health`);
  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }
  return res.json();
}

export async function fetchArticleContent(url) {
  const res = await fetch(`${API_BASE}/api/fetch-article`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }
  return res.json();
}

export async function analyzeArticleStream({ text, url, title, model }, onProgress) {
  const res = await fetch(`${API_BASE}/api/analyze/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, url, title, model }),
  });

  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }

  if (!res.body) {
    throw new Error("Streaming response is not supported by this browser.");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let finalReport = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() || "";

    for (const frame of frames) {
      const lines = frame.split("\n");
      for (const line of lines) {
        if (!line.startsWith("data:")) continue;
        const rawJson = line.slice(5).trim();
        if (!rawJson) continue;

        let event;
        try {
          event = JSON.parse(rawJson);
        } catch {
          continue;
        }

        if (event.type === "progress" && onProgress) {
          onProgress(event);
        } else if (event.type === "result") {
          finalReport = event.report;
        } else if (event.type === "error") {
          throw new Error(event.error || "Analysis failed.");
        }
      }
    }
  }

  if (!finalReport) {
    throw new Error("Analysis stream ended before returning a report.");
  }
  return finalReport;
}

export async function fetchHistory(search = "") {
  const params = new URLSearchParams();
  if (search.trim()) params.set("search", search.trim());
  const qs = params.toString() ? `?${params.toString()}` : "";
  const res = await fetch(`${API_BASE}/api/history${qs}`);
  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }
  return res.json();
}

export async function fetchReportById(analysisId) {
  const res = await fetch(`${API_BASE}/api/history/${encodeURIComponent(analysisId)}`);
  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }
  return res.json();
}

export async function deleteReportById(analysisId) {
  const res = await fetch(`${API_BASE}/api/history/${encodeURIComponent(analysisId)}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    throw new Error(await parseErrorResponse(res));
  }
  return res.json();
}
