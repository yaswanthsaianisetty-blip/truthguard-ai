"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root first, then backend/.env if present
BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

load_dotenv(ROOT_DIR / ".env")
load_dotenv(BASE_DIR / ".env", override=True)


class Config:
    """Central configuration for TruthGuard AI backend."""

    FLASK_ENV: str = os.getenv("FLASK_ENV", "development")
    FLASK_PORT: int = int(os.getenv("FLASK_PORT", "5000"))

    # CORS origins
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]

    # AI Provider ("openrouter" or "nvidia")
    AI_PROVIDER: str = os.getenv("AI_PROVIDER", "").strip().lower()

    # OpenRouter AI Configuration
    OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "").strip()
    OPENROUTER_BASE_URL: str = os.getenv(
        "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
    ).strip()
    OPENROUTER_MODEL: str = os.getenv(
        "OPENROUTER_MODEL", "nvidia/nemotron-3.5-lightning:free"
    ).strip()
    OPENROUTER_SITE_URL: str = os.getenv(
        "OPENROUTER_SITE_URL", "http://localhost:5173"
    ).strip()
    OPENROUTER_APP_NAME: str = os.getenv(
        "OPENROUTER_APP_NAME", "TruthGuard AI"
    ).strip()

    # Direct NVIDIA NIM API (Official OpenAI-compatible endpoint)
    NVIDIA_API_KEY: str = os.getenv("NVIDIA_API_KEY", "").strip()
    NVIDIA_API_BASE_URL: str = os.getenv(
        "NVIDIA_API_BASE_URL", "https://integrate.api.nvidia.com/v1"
    ).strip()
    NVIDIA_MODEL: str = os.getenv(
        "NVIDIA_MODEL", "nvidia/llama-3.3-nemotron-super-49b-v1.5"
    ).strip()

    # Modular Search Provider
    SEARCH_PROVIDER: str = os.getenv("SEARCH_PROVIDER", "tavily").strip().lower()
    TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "").strip()

    # SQLite Database
    _raw_db_path = os.getenv("DATABASE_PATH", "truthguard.db").strip()
    DATABASE_PATH: str = (
        _raw_db_path
        if os.path.isabs(_raw_db_path)
        else str(BASE_DIR / _raw_db_path)
    )

    # Reliability, Timeouts & Rate Limiting
    REQUEST_TIMEOUT_SECONDS: int = int(os.getenv("REQUEST_TIMEOUT_SECONDS", "45"))
    FETCH_TIMEOUT_SECONDS: int = int(os.getenv("FETCH_TIMEOUT_SECONDS", "15"))
    SEARCH_TIMEOUT_SECONDS: int = int(os.getenv("SEARCH_TIMEOUT_SECONDS", "15"))
    MAX_ARTICLE_CHARS: int = int(os.getenv("MAX_ARTICLE_CHARS", "25000"))
    MIN_ARTICLE_CHARS: int = 30
    MAX_CLAIMS_PER_ANALYSIS: int = int(os.getenv("MAX_CLAIMS_PER_ANALYSIS", "8"))
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))
    MAX_FETCH_BYTES: int = 2 * 1024 * 1024  # 2 MB cap on fetched web pages

    @classmethod
    def is_openrouter_configured(cls) -> bool:
        key = cls.OPENROUTER_API_KEY
        return bool(key and not key.startswith("sk-or-v1-your-"))

    @classmethod
    def is_nvidia_configured(cls) -> bool:
        key = cls.NVIDIA_API_KEY
        return bool(key and not key.startswith("nvapi-your-"))

    @classmethod
    def get_ai_provider(cls) -> str:
        if cls.AI_PROVIDER in {"openrouter", "nvidia"}:
            return cls.AI_PROVIDER
        if cls.is_openrouter_configured():
            return "openrouter"
        if cls.is_nvidia_configured():
            return "nvidia"
        return "openrouter"

    @classmethod
    def is_ai_configured(cls) -> bool:
        provider = cls.get_ai_provider()
        if provider == "openrouter":
            return cls.is_openrouter_configured()
        return cls.is_nvidia_configured()

    @classmethod
    def get_ai_config(cls) -> tuple[str, str, str, str]:
        """Return (provider, api_key, base_url, model) for the active AI backend."""
        provider = cls.get_ai_provider()
        if provider == "openrouter":
            return (
                "openrouter",
                cls.OPENROUTER_API_KEY,
                cls.OPENROUTER_BASE_URL,
                cls.OPENROUTER_MODEL,
            )
        return (
            "nvidia",
            cls.NVIDIA_API_KEY,
            cls.NVIDIA_API_BASE_URL,
            cls.NVIDIA_MODEL,
        )

    @classmethod
    def is_search_configured(cls) -> bool:
        if cls.SEARCH_PROVIDER == "tavily":
            key = cls.TAVILY_API_KEY
            return bool(key and not key.startswith("tvly-your-"))
        return False
