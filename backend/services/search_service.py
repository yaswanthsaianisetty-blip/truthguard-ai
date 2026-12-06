"""Modular Web Search Service with Tavily API integration and source credibility scoring."""

import re
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Optional
from urllib.parse import urlparse

import requests

from config import Config


class SearchServiceError(Exception):
    """Raised when the web search provider fails or is misconfigured."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class SearchEvidence:
    """Normalized web search result representing one external evidence source."""

    source_id: str
    title: str
    url: str
    domain: str
    snippet: str
    published_date: Optional[str] = None
    relevance_score: float = 0.0
    credibility_tier: str = "tier_3"
    credibility_label: str = "General Web Source"
    credibility_weight: float = 0.55

    def to_dict(self) -> dict:
        return asdict(self)


# Domain classifications for transparent source credibility indicators
GOVERNMENT_AND_INTL_DOMAINS = {
    "who.int",
    "un.org",
    "unesco.org",
    "worldbank.org",
    "imf.org",
    "oecd.org",
    "europa.eu",
    "ec.europa.eu",
    "ema.europa.eu",
    "cdc.gov",
    "nih.gov",
    "fda.gov",
    "nasa.gov",
    "noaa.gov",
    "epa.gov",
    "bls.gov",
    "census.gov",
    "sec.gov",
    "justice.gov",
    "whitehouse.gov",
    "congress.gov",
    "supremecourt.gov",
    "gov.uk",
    "nhs.uk",
    "parliament.uk",
    "canada.ca",
    "australia.gov.au",
}

ACADEMIC_AND_RESEARCH_DOMAINS = {
    "nature.com",
    "science.org",
    "sciencemag.org",
    "thelancet.com",
    "nejm.org",
    "bmj.com",
    "jamanetwork.com",
    "cell.com",
    "pnas.org",
    "pubmed.ncbi.nlm.nih.gov",
    "ncbi.nlm.nih.gov",
    "arxiv.org",
    "ieee.org",
    "acm.org",
    "springer.com",
    "sciencedirect.com",
    "jstor.org",
    "pewresearch.org",
    "brookings.edu",
    "rand.org",
    "ourworldindata.org",
}

FACT_CHECK_AND_WIRE_DOMAINS = {
    "reuters.com",
    "apnews.com",
    "afp.com",
    "bbc.com",
    "bbc.co.uk",
    "npr.org",
    "pbs.org",
    "snopes.com",
    "politifact.com",
    "factcheck.org",
    "fullfact.org",
    "britannica.com",
}

ESTABLISHED_NEWS_DOMAINS = {
    "nytimes.com",
    "washingtonpost.com",
    "wsj.com",
    "theguardian.com",
    "ft.com",
    "economist.com",
    "bloomberg.com",
    "cnbc.com",
    "cnn.com",
    "abcnews.go.com",
    "cbsnews.com",
    "nbcnews.com",
    "usatoday.com",
    "latimes.com",
    "time.com",
    "theatlantic.com",
    "dw.com",
    "aljazeera.com",
    "france24.com",
    "cbc.ca",
}


def _match_domain(domain: str, domain_set: set[str]) -> bool:
    return any(domain == d or domain.endswith(f".{d}") for d in domain_set)


def classify_source_credibility(url: str) -> tuple[str, str, str, float]:
    """
    Classify a source URL into a transparent credibility tier.
    Returns (domain, tier, label, weight).
    """
    hostname = (urlparse(url).hostname or "").lower().removeprefix("www.")

    if (
        hostname.endswith(".gov")
        or ".gov." in hostname
        or hostname.endswith(".mil")
        or hostname.endswith(".int")
        or _match_domain(hostname, GOVERNMENT_AND_INTL_DOMAINS)
    ):
        return hostname, "tier_1", "Official / Government / IGO", 0.95

    if (
        hostname.endswith(".edu")
        or ".ac." in hostname
        or _match_domain(hostname, ACADEMIC_AND_RESEARCH_DOMAINS)
    ):
        return hostname, "tier_1", "Academic / Peer-Reviewed Research", 0.92

    if _match_domain(hostname, FACT_CHECK_AND_WIRE_DOMAINS):
        return hostname, "tier_1", "Wire Service / Fact-Check / Reference", 0.90

    if _match_domain(hostname, ESTABLISHED_NEWS_DOMAINS):
        return hostname, "tier_2", "Established News Organization", 0.80

    if hostname.endswith(".org"):
        return hostname, "tier_2", "Nonprofit / Institutional (.org)", 0.70

    return hostname, "tier_3", "General Web Source", 0.50


def _extract_date_hint(raw_date: Optional[str], url: str, snippet: str) -> Optional[str]:
    """
    Return published date if explicitly provided by the search API or unambiguous
    ISO/URL date segment. Never fabricates a date.
    """
    if raw_date and isinstance(raw_date, str) and raw_date.strip():
        return raw_date.strip()[:32]

    # Check common YYYY/MM/DD or YYYY-MM-DD patterns in URL path
    url_match = re.search(r"/(20\d{2}|19\d{2})[-/](0[1-9]|1[0-2])[-/](0[1-9]|[12]\d|3[01])(?:/|$)", url)
    if url_match:
        return f"{url_match.group(1)}-{url_match.group(2)}-{url_match.group(3)}"

    # Check ISO date explicitly printed in snippet
    iso_match = re.search(r"\b(20\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]))\b", snippet or "")
    if iso_match:
        return iso_match.group(1)

    return None


class SearchProvider(ABC):
    """Abstract interface for modular internet search providers."""

    @abstractmethod
    def search(
        self,
        query: str,
        max_results: int = 6,
        search_depth: str = "advanced",
        topic: str = "general",
    ) -> list[SearchEvidence]:
        """Search the web and return normalized SearchEvidence records."""
        raise NotImplementedError


class TavilySearchProvider(SearchProvider):
    """Tavily Search API implementation (https://api.tavily.com/search)."""

    ENDPOINT = "https://api.tavily.com/search"

    def __init__(self, api_key: str, timeout: int = 15):
        self.api_key = api_key
        self.timeout = timeout

    def search(
        self,
        query: str,
        max_results: int = 6,
        search_depth: str = "advanced",
        topic: str = "general",
    ) -> list[SearchEvidence]:
        if not self.api_key or self.api_key.startswith("tvly-your-"):
            raise SearchServiceError(
                "TAVILY_API_KEY is not configured in backend environment variables.",
                503,
            )

        payload = {
            "query": query[:400],
            "search_depth": search_depth,
            "topic": topic,
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
            "include_images": False,
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        try:
            resp = requests.post(
                self.ENDPOINT,
                json=payload,
                headers=headers,
                timeout=self.timeout,
            )
        except requests.exceptions.Timeout as exc:
            raise SearchServiceError(
                "Web search request timed out. Please try again.", 504
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise SearchServiceError(
                f"Failed to reach Tavily Search API: {exc}", 502
            ) from exc

        if resp.status_code in {401, 403}:
            raise SearchServiceError(
                "Tavily API authentication failed. Please check TAVILY_API_KEY.", 401
            )
        if resp.status_code == 429:
            raise SearchServiceError(
                "Tavily API rate limit reached. Please wait a moment and retry.", 429
            )
        if resp.status_code >= 400:
            detail = ""
            try:
                detail = resp.json().get("detail", "") or resp.text[:200]
            except Exception:
                detail = resp.text[:200]
            raise SearchServiceError(
                f"Tavily Search API error (HTTP {resp.status_code}): {detail}", 502
            )

        data = resp.json()
        raw_results = data.get("results", [])

        evidence_list: list[SearchEvidence] = []
        for idx, item in enumerate(raw_results):
            url = (item.get("url") or "").strip()
            if not url:
                continue
            title = (item.get("title") or "Untitled Source").strip()
            snippet = (item.get("content") or "").strip()
            raw_date = item.get("published_date")
            score = float(item.get("score") or 0.0)

            domain, tier, label, weight = classify_source_credibility(url)
            pub_date = _extract_date_hint(raw_date, url, snippet)

            evidence_list.append(
                SearchEvidence(
                    source_id=f"S{idx + 1}",
                    title=title,
                    url=url,
                    domain=domain,
                    snippet=snippet,
                    published_date=pub_date,
                    relevance_score=round(score, 3),
                    credibility_tier=tier,
                    credibility_label=label,
                    credibility_weight=weight,
                )
            )

        # Prioritize higher credibility tier and relevance while preserving distinct domains
        evidence_list.sort(
            key=lambda e: (e.credibility_weight * 0.55 + min(e.relevance_score, 1.0) * 0.45),
            reverse=True,
        )
        return evidence_list


def get_search_provider() -> SearchProvider:
    """Factory returning the configured modular search provider."""
    provider_name = Config.SEARCH_PROVIDER
    if provider_name == "tavily":
        return TavilySearchProvider(
            api_key=Config.TAVILY_API_KEY,
            timeout=Config.SEARCH_TIMEOUT_SECONDS,
        )
    raise SearchServiceError(
        f"Unsupported SEARCH_PROVIDER '{provider_name}'. Supported: tavily.", 500
    )


def search_evidence_for_claim(
    claim_text: str,
    search_queries: Optional[list[str]] = None,
    provider: Optional[SearchProvider] = None,
    max_sources: int = 6,
) -> list[SearchEvidence]:
    """
    Execute web research for a claim across one or more queries,
    deduplicate URLs, and rank authoritative, independent sources.
    """
    active_provider = provider or get_search_provider()
    queries = [q.strip() for q in (search_queries or []) if q and q.strip()]
    if not queries:
        queries = [claim_text[:280]]

    seen_urls: set[str] = set()
    collected: list[SearchEvidence] = []

    for q_idx, query in enumerate(queries[:2]):
        depth = "advanced" if q_idx == 0 else "basic"
        results = active_provider.search(
            query=query,
            max_results=max_sources,
            search_depth=depth,
            topic="general",
        )
        for item in results:
            normalized_url = item.url.rstrip("/")
            if normalized_url in seen_urls:
                continue
            seen_urls.add(normalized_url)
            collected.append(item)

    # Sort combined results by blended credibility & relevance, re-assign sequential IDs
    collected.sort(
        key=lambda e: (e.credibility_weight * 0.55 + min(e.relevance_score, 1.0) * 0.45),
        reverse=True,
    )
    trimmed = collected[:max_sources]
    for idx, ev in enumerate(trimmed):
        ev.source_id = f"S{idx + 1}"

    return trimmed
