"""Services package for TruthGuard AI."""

from .ai_service import AIServiceError, NemotronAIService
from .article_extractor import (
    ArticleExtractionError,
    ExtractedArticle,
    fetch_article_from_url,
    process_input,
    validate_public_url,
)
from .fact_checker import FactCheckReport, run_fact_check_pipeline
from .search_service import (
    SearchEvidence,
    SearchProvider,
    SearchServiceError,
    TavilySearchProvider,
    get_search_provider,
)

__all__ = [
    "AIServiceError",
    "NemotronAIService",
    "ArticleExtractionError",
    "ExtractedArticle",
    "fetch_article_from_url",
    "process_input",
    "validate_public_url",
    "FactCheckReport",
    "run_fact_check_pipeline",
    "SearchEvidence",
    "SearchProvider",
    "SearchServiceError",
    "TavilySearchProvider",
    "get_search_provider",
]
