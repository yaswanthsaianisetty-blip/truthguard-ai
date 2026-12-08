
"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv


# ---------------------------------------------------------
# PROJECT PATHS
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

# Environment variable priority:
# 1. Variables already supplied by the hosting platform
# 2. Project-root .env
# 3. backend/.env
#
# override=False ensures existing environment variables
# are not accidentally replaced.

load_dotenv(ROOT_DIR / ".env", override=False)
load_dotenv(BASE_DIR / ".env", override=False)


def env_int(name: str, default: int) -> int:
    """Read an integer environment variable safely."""
    value = os.getenv(name, str(default)).strip()

    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def env_list(name: str, default: str) -> list[str]:
    """Read a comma-separated environment variable."""
    value = os.getenv(name, default)

    return [
        item.strip().rstrip("/")
        for item in value.split(",")
        if item.strip()
    ]


class Config:
    """Central configuration for TruthGuard AI backend."""

    # -----------------------------------------------------
    # FLASK
    # -----------------------------------------------------

    FLASK_ENV = os.getenv(
        "FLASK_ENV", "development"
    ).strip().lower()

    FLASK_PORT = env_int("FLASK_PORT", 5000)

    # -----------------------------------------------------
    # CORS
    # -----------------------------------------------------

    CORS_ORIGINS = env_list(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )

    # -----------------------------------------------------
    # AI PROVIDER
    # -----------------------------------------------------

    AI_PROVIDER = os.getenv(
        "AI_PROVIDER", "openrouter"
    ).strip().lower()

    # -----------------------------------------------------
    # OPENROUTER
    # -----------------------------------------------------

    OPENROUTER_API_KEY = os.getenv(
        "OPENROUTER_API_KEY", ""
    ).strip()

    OPENROUTER_BASE_URL = os.getenv(
        "OPENROUTER_BASE_URL",
        "https://openrouter.ai/api/v1",
    ).strip().rstrip("/")

    OPENROUTER_MODEL = os.getenv(
        "OPENROUTER_MODEL",
        "nvidia/nemotron-3.5-lightning:free",
    ).strip()

    OPENROUTER_SITE_URL = os.getenv(
        "OPENROUTER_SITE_URL",
        "http://localhost:5173",
    ).strip()

    OPENROUTER_APP_NAME = os.getenv(
        "OPENROUTER_APP_NAME",
        "TruthGuard AI",
    ).strip()

    # -----------------------------------------------------
    # NVIDIA NIM
    # -----------------------------------------------------

    NVIDIA_API_KEY = os.getenv(
        "NVIDIA_API_KEY", ""
    ).strip()

    NVIDIA_API_BASE_URL = os.getenv(
        "NVIDIA_API_BASE_URL",
        "https://integrate.api.nvidia.com/v1",
    ).strip().rstrip("/")

    NVIDIA_MODEL = os.getenv(
        "NVIDIA_MODEL",
        "nvidia/llama-3.3-nemotron-super-49b-v1.5",
    ).strip()

    # -----------------------------------------------------
    # SEARCH PROVIDER
    # -----------------------------------------------------

    SEARCH_PROVIDER = os.getenv(
        "SEARCH_PROVIDER", "tavily"
    ).strip().lower()

    TAVILY_API_KEY = os.getenv(
        "TAVILY_API_KEY", ""
    ).strip()

    # -----------------------------------------------------
    # DATABASE
    # -----------------------------------------------------

    _raw_db_path = os.getenv(
        "DATABASE_PATH", "truthguard.db"
    ).strip()

    DATABASE_PATH = str(
        Path(_raw_db_path)
        if Path(_raw_db_path).is_absolute()
        else BASE_DIR / _raw_db_path
    )

    # -----------------------------------------------------
    # TIMEOUTS AND LIMITS
    # -----------------------------------------------------

    REQUEST_TIMEOUT_SECONDS = env_int(
        "REQUEST_TIMEOUT_SECONDS", 90
    )

    FETCH_TIMEOUT_SECONDS = env_int(
        "FETCH_TIMEOUT_SECONDS", 15
    )

    SEARCH_TIMEOUT_SECONDS = env_int(
        "SEARCH_TIMEOUT_SECONDS", 15
    )

    MAX_ARTICLE_CHARS = env_int(
        "MAX_ARTICLE_CHARS", 25000
    )

    MIN_ARTICLE_CHARS = 30

    MAX_CLAIMS_PER_ANALYSIS = env_int(
        "MAX_CLAIMS_PER_ANALYSIS", 8
    )

    RATE_LIMIT_PER_MINUTE = env_int(
        "RATE_LIMIT_PER_MINUTE", 20
    )

    MAX_FETCH_BYTES = 2 * 1024 * 1024

    # -----------------------------------------------------
    # API KEY VALIDATION
    # -----------------------------------------------------

    @classmethod
    def is_openrouter_configured(cls) -> bool:
        key = cls.OPENROUTER_API_KEY

        return bool(
            key
            and not key.startswith("sk-or-v1-your-")
            and key.lower() not in {"your_api_key", "change_me"}
        )

    @classmethod
    def is_nvidia_configured(cls) -> bool:
        key = cls.NVIDIA_API_KEY

        return bool(
            key
            and not key.startswith("nvapi-your-")
            and key.lower() not in {"your_api_key", "change_me"}
        )

    # -----------------------------------------------------
    # PROVIDER SELECTION
    # -----------------------------------------------------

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
        """Return provider, API key, base URL, and model."""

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

    # -----------------------------------------------------
    # SEARCH CONFIGURATION
    # -----------------------------------------------------

    @classmethod
    def is_search_configured(cls) -> bool:
        if cls.SEARCH_PROVIDER == "tavily":
            key = cls.TAVILY_API_KEY

            return bool(
                key
                and not key.startswith("tvly-your-")
                and key.lower() not in {"your_api_key", "change_me"}
            )

        return False
