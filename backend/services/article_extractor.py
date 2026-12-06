"""Article URL validation (with SSRF protection) and readable text extraction."""

import ipaddress
import re
import socket
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from config import Config

BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata.google.internal",
    "metadata",
}

CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; TruthGuardAI/1.0; +https://truthguard.local) "
        "AppleWebKit/537.36 (KHTML, like Gecko)"
    ),
    "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


class ArticleExtractionError(Exception):
    """Raised when URL validation, network fetching, or parsing fails."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


@dataclass
class ExtractedArticle:
    """Structured result of extracting readable content from text or URL."""

    title: str
    text: str
    source_url: Optional[str] = None
    domain: Optional[str] = None
    published_date: Optional[str] = None
    word_count: int = 0
    char_count: int = 0
    truncated: bool = False


def _is_disallowed_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True if IP address is private, loopback, link-local, or non-global."""
    # Unwrap IPv4-mapped IPv6 addresses such as ::ffff:127.0.0.1
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped:
        ip_obj = ip_obj.ipv4_mapped

    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or not ip_obj.is_global
    ):
        return True

    if isinstance(ip_obj, ipaddress.IPv4Address) and ip_obj in CGNAT_NETWORK:
        return True

    return False


def validate_public_url(url: str) -> str:
    """
    Validate that a URL uses HTTP/HTTPS and resolves exclusively to public IPs.
    Protects against SSRF targeting localhost, LAN, or cloud metadata endpoints.
    """
    if not url or not isinstance(url, str):
        raise ArticleExtractionError("Please provide a valid article URL.", 400)

    cleaned = url.strip()
    parsed = urlparse(cleaned)

    if parsed.scheme.lower() not in {"http", "https"}:
        raise ArticleExtractionError(
            "Only http:// and https:// URLs are supported.", 400
        )

    if not parsed.netloc or not parsed.hostname:
        raise ArticleExtractionError("URL must include a valid domain name.", 400)

    if parsed.username or parsed.password:
        raise ArticleExtractionError(
            "URLs containing embedded credentials are not allowed.", 400
        )

    hostname = parsed.hostname.strip().lower().rstrip(".")
    if (
        hostname in BLOCKED_HOSTNAMES
        or hostname.endswith(".local")
        or hostname.endswith(".internal")
        or hostname.endswith(".localhost")
    ):
        raise ArticleExtractionError(
            "Access to local or internal network addresses is blocked for security.", 403
        )

    # Check if hostname is already an IP literal
    try:
        ip_literal = ipaddress.ip_address(hostname)
    except ValueError:
        ip_literal = None

    if ip_literal is not None:
        if _is_disallowed_ip(ip_literal):
            raise ArticleExtractionError(
                "Access to private, loopback, or reserved IP addresses is blocked.", 403
            )
        return cleaned

    # Resolve DNS and verify every resolved IP is public
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        addr_info = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ArticleExtractionError(
            f"Could not resolve hostname '{hostname}'. Please verify the URL.", 400
        ) from exc

    if not addr_info:
        raise ArticleExtractionError(
            f"No network addresses found for '{hostname}'.", 400
        )

    for entry in addr_info:
        ip_str = entry[4][0]
        # Strip IPv6 zone identifier if present
        ip_str = ip_str.split("%")[0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
        except ValueError as exc:
            raise ArticleExtractionError(
                f"Invalid resolved IP address for '{hostname}'.", 400
            ) from exc

        if _is_disallowed_ip(ip_obj):
            raise ArticleExtractionError(
                "Target domain resolves to a restricted private or internal network.", 403
            )

    return cleaned


def _extract_meta_date(soup: BeautifulSoup) -> Optional[str]:
    """Extract publication date from standard HTML meta tags or <time> elements."""
    meta_selectors = [
        ("meta", {"property": "article:published_time"}),
        ("meta", {"name": "pubdate"}),
        ("meta", {"name": "publishdate"}),
        ("meta", {"name": "date"}),
        ("meta", {"name": "DC.date.issued"}),
        ("meta", {"itemprop": "datePublished"}),
    ]
    for tag, attrs in meta_selectors:
        el = soup.find(tag, attrs=attrs)
        if el and el.get("content"):
            val = el["content"].strip()
            if val:
                return val[:32]

    time_el = soup.find("time")
    if time_el:
        dt = (time_el.get("datetime") or time_el.get_text(strip=True) or "").strip()
        if dt:
            return dt[:32]
    return None


def _clean_whitespace(text: str) -> str:
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_readable_from_html(html: str, source_url: str) -> ExtractedArticle:
    """Parse HTML and extract title, publication metadata, and readable body text."""
    soup = BeautifulSoup(html, "html.parser")

    # Title extraction
    title = ""
    og_title = soup.find("meta", attrs={"property": "og:title"})
    if og_title and og_title.get("content"):
        title = og_title["content"].strip()
    if not title and soup.title and soup.title.string:
        title = soup.title.string.strip()
    if not title:
        h1 = soup.find("h1")
        if h1:
            title = h1.get_text(" ", strip=True)

    published_date = _extract_meta_date(soup)

    # Remove boilerplate & non-content elements
    for tag_name in [
        "script",
        "style",
        "noscript",
        "svg",
        "iframe",
        "nav",
        "footer",
        "aside",
        "form",
        "button",
    ]:
        for node in soup.find_all(tag_name):
            node.decompose()

    # Prefer <article> or <main> container when substantial
    candidate_root = None
    for selector in ["article", "main", '[role="main"]']:
        found = soup.select_one(selector)
        if found and len(found.get_text(" ", strip=True)) >= 200:
            candidate_root = found
            break

    root = candidate_root if candidate_root is not None else (soup.body or soup)

    paragraphs = []
    for block in root.find_all(["h1", "h2", "h3", "p", "li"]):
        txt = block.get_text(" ", strip=True)
        if len(txt) >= 25 or block.name in {"h1", "h2", "h3"}:
            paragraphs.append(txt)

    if len(" ".join(paragraphs)) < 120:
        # Fallback to plain text extraction
        body_text = root.get_text("\n", strip=True)
    else:
        body_text = "\n\n".join(paragraphs)

    cleaned = _clean_whitespace(body_text)
    if len(cleaned) < Config.MIN_ARTICLE_CHARS:
        raise ArticleExtractionError(
            "Unable to extract enough readable article text from this page. "
            "The site may require JavaScript rendering or block automated access. "
            "Try pasting the article text directly.",
            422,
        )

    truncated = False
    if len(cleaned) > Config.MAX_ARTICLE_CHARS:
        cleaned = cleaned[: Config.MAX_ARTICLE_CHARS].rsplit(" ", 1)[0]
        truncated = True

    parsed = urlparse(source_url)
    domain = (parsed.hostname or "").lower()
    if not title:
        title = f"Article from {domain or 'Web Source'}"

    return ExtractedArticle(
        title=title[:300],
        text=cleaned,
        source_url=source_url,
        domain=domain,
        published_date=published_date,
        word_count=len(cleaned.split()),
        char_count=len(cleaned),
        truncated=truncated,
    )


def fetch_article_from_url(url: str) -> ExtractedArticle:
    """
    Safely fetch an article from a public URL with SSRF protection,
    redirect validation, size limits, and readable content extraction.
    """
    current_url = validate_public_url(url)
    max_redirects = 5

    session = requests.Session()
    response = None

    try:
        for _ in range(max_redirects + 1):
            try:
                response = session.get(
                    current_url,
                    headers=DEFAULT_HEADERS,
                    timeout=Config.FETCH_TIMEOUT_SECONDS,
                    allow_redirects=False,
                    stream=True,
                )
            except requests.exceptions.Timeout as exc:
                raise ArticleExtractionError(
                    "Timed out while trying to reach the article website.", 504
                ) from exc
            except requests.exceptions.SSLError as exc:
                raise ArticleExtractionError(
                    "SSL/TLS verification failed for the target website.", 502
                ) from exc
            except requests.exceptions.RequestException as exc:
                raise ArticleExtractionError(
                    f"Unable to fetch the article URL: {exc}", 502
                ) from exc

            if response.status_code in {301, 302, 303, 307, 308}:
                location = response.headers.get("Location")
                response.close()
                if not location:
                    raise ArticleExtractionError(
                        "Target website returned an invalid redirect.", 502
                    )
                next_url = urljoin(current_url, location)
                current_url = validate_public_url(next_url)
                continue

            break
        else:
            raise ArticleExtractionError(
                "Too many redirects when fetching the article URL.", 502
            )

        if response.status_code == 403 or response.status_code == 401:
            raise ArticleExtractionError(
                f"The website denied access (HTTP {response.status_code}). "
                "Please copy and paste the article text instead.",
                422,
            )
        if response.status_code == 404:
            raise ArticleExtractionError(
                "The article page was not found (HTTP 404).", 404
            )
        if response.status_code >= 400:
            raise ArticleExtractionError(
                f"Target website returned an error (HTTP {response.status_code}).", 502
            )

        content_type = (response.headers.get("Content-Type") or "").lower()
        if content_type and not any(
            allowed in content_type
            for allowed in ("text/html", "application/xhtml+xml", "text/plain")
        ):
            raise ArticleExtractionError(
                f"Unsupported content type '{content_type}'. Only web articles and plain text are supported.",
                415,
            )

        chunks = []
        total_bytes = 0
        for chunk in response.iter_content(chunk_size=16384):
            if chunk:
                total_bytes += len(chunk)
                if total_bytes > Config.MAX_FETCH_BYTES:
                    break
                chunks.append(chunk)

        raw_bytes = b"".join(chunks)
        encoding = response.encoding or response.apparent_encoding or "utf-8"
        decoded = raw_bytes.decode(encoding, errors="replace")

        if "text/plain" in content_type:
            cleaned = _clean_whitespace(decoded)
            if len(cleaned) < Config.MIN_ARTICLE_CHARS:
                raise ArticleExtractionError(
                    "Fetched text content is too short to analyze.", 422
                )
            truncated = False
            if len(cleaned) > Config.MAX_ARTICLE_CHARS:
                cleaned = cleaned[: Config.MAX_ARTICLE_CHARS].rsplit(" ", 1)[0]
                truncated = True
            domain = (urlparse(current_url).hostname or "").lower()
            return ExtractedArticle(
                title=f"Text Document ({domain})",
                text=cleaned,
                source_url=current_url,
                domain=domain,
                word_count=len(cleaned.split()),
                char_count=len(cleaned),
                truncated=truncated,
            )

        return extract_readable_from_html(decoded, current_url)
    finally:
        if response is not None:
            response.close()
        session.close()


def process_input(
    text: Optional[str] = None,
    url: Optional[str] = None,
    title: Optional[str] = None,
) -> ExtractedArticle:
    """
    Step 1 of the Fact-Checking Agent:
    Validate and normalize either pasted article text or a fetched article URL.
    """
    cleaned_text = _clean_whitespace(text or "")
    cleaned_url = (url or "").strip() or None
    cleaned_title = (title or "").strip()[:300]

    if cleaned_text:
        if len(cleaned_text) < Config.MIN_ARTICLE_CHARS:
            raise ArticleExtractionError(
                f"Article text is too short. Please provide at least {Config.MIN_ARTICLE_CHARS} characters.",
                400,
            )
        truncated = False
        if len(cleaned_text) > Config.MAX_ARTICLE_CHARS:
            cleaned_text = cleaned_text[: Config.MAX_ARTICLE_CHARS].rsplit(" ", 1)[0]
            truncated = True

        domain = None
        if cleaned_url:
            cleaned_url = validate_public_url(cleaned_url)
            domain = (urlparse(cleaned_url).hostname or "").lower()

        if not cleaned_title:
            first_line = cleaned_text.split("\n", 1)[0].strip()
            cleaned_title = (
                first_line[:110] + ("..." if len(first_line) > 110 else "")
                if first_line
                else "Submitted Text Analysis"
            )

        return ExtractedArticle(
            title=cleaned_title,
            text=cleaned_text,
            source_url=cleaned_url,
            domain=domain,
            word_count=len(cleaned_text.split()),
            char_count=len(cleaned_text),
            truncated=truncated,
        )

    if cleaned_url:
        extracted = fetch_article_from_url(cleaned_url)
        if cleaned_title:
            extracted.title = cleaned_title
        return extracted

    raise ArticleExtractionError(
        "Please paste article text or enter an article URL to analyze.", 400
    )
