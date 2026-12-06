# TruthGuard AI — Intelligent Fake News & Misinformation Detection Agent

TruthGuard AI is a full-stack AI fact-checking web application powered by **NVIDIA Nemotron** (via NVIDIA NIM API) and **Tavily Web Search**. It extracts verifiable factual claims from pasted text or live article URLs, searches reliable web sources, checks source credibility and publication recency, and generates structured, evidence-grounded fact-checking reports saved in SQLite.

---

## Architecture Overview

```text
User Input (Text or URL)
        ↓
[1] Article Extraction & SSRF Validation (backend/services/article_extractor.py)
        ↓
[2] Claim Extraction Agent — NVIDIA Nemotron (backend/services/fact_checker.py)
        ↓
[3] Web Research Agent — Modular Search / Tavily API (backend/services/search_service.py)
        ↓
[4] Evidence Verification (Credibility Tiering, Domain Diversity, Recency)
        ↓
[5] NVIDIA Nemotron Reasoning + Strict Anti-Hallucination Citation Guard
        ↓
[6] Structured Fact-Checking Report + SQLite Persistence (backend/database/db.py)
        ↓
React + Tailwind Cybersecurity Results Dashboard & History Archive
```

---

## Project Structure

```text
.
├── .env.example                 # Environment variable template (never commit real .env)
├── .gitignore
├── README.md
├── backend/
│   ├── app.py                   # Flask REST + SSE streaming API, CORS, rate limiter
│   ├── config.py                # Environment configuration loader
│   ├── requirements.txt         # Python dependencies
│   ├── pytest.ini
│   ├── database/
│   │   ├── __init__.py
│   │   └── db.py                # SQLite schema & CRUD for analyses and claims
│   ├── services/
│   │   ├── __init__.py
│   │   ├── ai_service.py        # Official NVIDIA Nemotron NIM API client
│   │   ├── article_extractor.py # SSRF-safe URL fetching & BeautifulSoup extraction
│   │   ├── fact_checker.py      # 6-stage agent pipeline & report generation
│   │   └── search_service.py    # Modular SearchProvider ABC + TavilySearchProvider
│   └── tests/
│       ├── test_api.py
│       ├── test_database.py
│       ├── test_fact_checker.py
│       └── test_ssrf_and_extractor.py
└── frontend/
    ├── index.html
    ├── package.json
    ├── postcss.config.js
    ├── tailwind.config.js
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── index.css
        ├── main.jsx
        ├── services/api.js
        └── components/
            ├── AgentPipelineProgress.jsx
            ├── AnalyzePage.jsx
            ├── ClaimCard.jsx
            ├── Footer.jsx
            ├── HistoryPage.jsx
            ├── HomePage.jsx
            ├── Navbar.jsx
            ├── ResultsDashboard.jsx
            └── VerdictBadge.jsx
```

---

## Prerequisites

- **Python 3.10+** (verified with Python 3.13)
- **Node.js 18+ & npm** (for the React + Vite frontend)
- **OpenRouter API Key** from [openrouter.ai](https://openrouter.ai) (or optional NVIDIA NIM API Key from [build.nvidia.com](https://build.nvidia.com))
- **Tavily Search API Key** from [tavily.com](https://tavily.com)

---

## Setup & Local Installation

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the project root and add your real keys:

```bash
cp .env.example .env
```

Edit `.env` (OpenRouter AI default):

```env
AI_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-v1-your-real-openrouter-key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=nvidia/nemotron-3.5-lightning:free

SEARCH_PROVIDER=tavily
TAVILY_API_KEY=tvly-your-real-key
```

You can pick any active NVIDIA Nemotron (or other) model slug from OpenRouter either in `.env` (`OPENROUTER_MODEL`) or directly in the **AI Model (OpenRouter)** selector on the Analyze page.

> **Security Note:** API keys are read exclusively by the Flask backend and are never exposed to the React frontend.

---

### 2. Install & Run the Backend (Flask)

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

The Flask API starts on `http://127.0.0.1:5000`.

#### Run Backend Automated Tests

```bash
cd backend
pytest -v
```

---

### 3. Install & Run the Frontend (React + Vite)

In a new terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:5000`.

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Backend health and API configuration status (no secrets returned) |
| `POST` | `/api/fetch-article` | SSRF-protected URL fetch & readable text extraction |
| `POST` | `/api/analyze` | Synchronous 6-stage fact-check pipeline returning JSON report |
| `POST` | `/api/analyze/stream` | Server-Sent Events (SSE) stream emitting live stage progress + final report |
| `GET` | `/api/history` | List saved analyses from SQLite (supports `?search=...`) |
| `GET` | `/api/history/<id>` | Retrieve full saved fact-checking report |
| `DELETE` | `/api/history/<id>` | Delete a saved report |

---

## Result Categories

- **SUPPORTED** — Reliable evidence directly supports the claim.
- **FALSE** — Reliable evidence contradicts or disproves the claim.
- **MISLEADING** — Presents partial information without essential context.
- **OUTDATED** — Previously accurate, but superseded by newer evidence.
- **UNVERIFIED** — Available evidence is insufficient; TruthGuard AI never forces a verdict or invents citations.
