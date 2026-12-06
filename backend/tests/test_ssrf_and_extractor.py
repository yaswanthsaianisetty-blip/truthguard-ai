"""Tests for SSRF protection and readable HTML article extraction."""

import socket
from unittest.mock import MagicMock, patch

import pytest

from services.article_extractor import (
    ArticleExtractionError,
    extract_readable_from_html,
    fetch_article_from_url,
    process_input,
    validate_public_url,
)


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "ftp://example.com/file.txt",
        "file:///etc/passwd",
        "http://localhost:5000/secret",
        "http://127.0.0.1/admin",
        "http://10.0.0.5/internal",
        "http://172.16.0.1/panel",
        "http://192.168.1.1/router",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]:8080/",
        "http://[::ffff:127.0.0.1]/",
        "http://100.64.0.1/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://service.local/api",
        "https://user:pass@example.com/article",
    ],
)
def test_validate_public_url_blocks_private_and_invalid_urls(bad_url):
    with pytest.raises(ArticleExtractionError):
        validate_public_url(bad_url)


def test_validate_public_url_blocks_dns_resolving_to_private_ip():
    fake_addr_info = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.20.30.40", 443))
    ]
    with patch("services.article_extractor.socket.getaddrinfo", return_value=fake_addr_info):
        with pytest.raises(ArticleExtractionError) as exc_info:
            validate_public_url("https://rebind.example.org/news")
        assert exc_info.value.status_code == 403


def test_validate_public_url_allows_public_ip():
    fake_addr_info = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
    ]
    with patch("services.article_extractor.socket.getaddrinfo", return_value=fake_addr_info):
        result = validate_public_url("https://example.org/news-story")
        assert result == "https://example.org/news-story"


def test_extract_readable_from_html_strips_boilerplate():
    html = """
    <html>
      <head>
        <title>Global Solar Output Rises</title>
        <meta property="og:title" content="Global Solar Output Rises in 2025" />
        <meta property="article:published_time" content="2025-11-12" />
      </head>
      <body>
        <nav>Home | Politics | Subscribe</nav>
        <article>
          <h1>Global Solar Output Rises in 2025</h1>
          <p>According to the International Energy Agency report, global solar PV generation increased significantly across multiple regions.</p>
          <p>Utility-scale installations accounted for over half of newly commissioned renewable capacity during the reporting period.</p>
        </article>
        <footer>Copyright 2025 Example News</footer>
      </body>
    </html>
    """
    extracted = extract_readable_from_html(html, "https://www.reuters.com/energy/solar-2025")
    assert extracted.title == "Global Solar Output Rises in 2025"
    assert extracted.published_date == "2025-11-12"
    assert extracted.domain == "www.reuters.com"
    assert "International Energy Agency" in extracted.text
    assert "Subscribe" not in extracted.text
    assert "Copyright 2025" not in extracted.text


def test_fetch_article_blocks_redirect_to_localhost():
    fake_public_dns = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
    ]
    redirect_resp = MagicMock()
    redirect_resp.status_code = 302
    redirect_resp.headers = {"Location": "http://127.0.0.1:5000/api/health"}

    with patch("services.article_extractor.socket.getaddrinfo", return_value=fake_public_dns):
        with patch("services.article_extractor.requests.Session.get", return_value=redirect_resp):
            with pytest.raises(ArticleExtractionError) as exc_info:
                fetch_article_from_url("https://example.org/redirect")
            assert exc_info.value.status_code == 403


def test_process_input_rejects_short_or_empty_text():
    with pytest.raises(ArticleExtractionError):
        process_input(text="Too short")
    with pytest.raises(ArticleExtractionError):
        process_input(text="", url="")
