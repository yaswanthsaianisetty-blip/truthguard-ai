"""API endpoint tests for TruthGuard AI Flask backend."""

import json
from unittest.mock import patch

from app import create_app
from services.article_extractor import ExtractedArticle


def test_health_endpoint(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "api.db"),
            "RATE_LIMIT_PER_MINUTE": 50,
        }
    )
    client = app.test_client()

    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["ai_provider"] in {"openrouter", "nvidia"}
    assert "ai_configured" in data
    assert "openrouter_configured" in data
    assert "nvidia_configured" in data
    assert "search_configured" in data
    # Never expose actual secrets
    assert "OPENROUTER_API_KEY" not in data
    assert "NVIDIA_API_KEY" not in data
    assert "TAVILY_API_KEY" not in data


def test_fetch_article_ssrf_and_success(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "api.db"),
            "RATE_LIMIT_PER_MINUTE": 50,
        }
    )
    client = app.test_client()

    # SSRF attempt must be rejected
    bad_resp = client.post(
        "/api/fetch-article", json={"url": "http://127.0.0.1:5000/api/health"}
    )
    assert bad_resp.status_code == 403

    fake_article = ExtractedArticle(
        title="Mocked Article Title",
        text="This is a sufficiently long mocked readable article body for testing extraction.",
        source_url="https://example.org/news",
        domain="example.org",
        published_date="2026-10-01",
        word_count=12,
        char_count=81,
        truncated=False,
    )
    with patch("app.fetch_article_from_url", return_value=fake_article):
        ok_resp = client.post(
            "/api/fetch-article", json={"url": "https://example.org/news"}
        )
        assert ok_resp.status_code == 200
        assert ok_resp.get_json()["title"] == "Mocked Article Title"


def test_analyze_stream_and_history_endpoints(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "api.db"),
            "RATE_LIMIT_PER_MINUTE": 50,
        }
    )
    client = app.test_client()

    fake_report = {
        "analysis_id": "test-uuid-123",
        "article_title": "Test Headline",
        "source_url": None,
        "article_excerpt": "Test excerpt",
        "analyzed_at": "2026-12-04T12:00:00+00:00",
        "summary": {
            "overall_verdict": "SUPPORTED",
            "overall_assessment": "All claims supported.",
            "total_claims": 1,
            "verdict_counts": {
                "SUPPORTED": 1,
                "FALSE": 0,
                "MISLEADING": 0,
                "UNVERIFIED": 0,
                "OUTDATED": 0,
            },
        },
        "claims": [
            {
                "claim_index": 1,
                "claim_text": "Water boils at 100C at sea level.",
                "verdict": "SUPPORTED",
                "confidence_level": "Strong Evidence Basis",
                "confidence_score": 90,
                "confidence_justification": "Verified by multiple scientific references.",
                "explanation": "Standard atmospheric boiling point of water.",
                "supporting_evidence": [],
                "contradicting_evidence": [],
                "neutral_evidence": [],
            }
        ],
    }

    def fake_pipeline(**kwargs):
        cb = kwargs.get("progress_callback")
        if cb:
            cb("input_processing", "done", "Processed", 20, {})
            cb("final_report", "done", "Done", 100, {})
        return fake_report

    with patch("app.run_fact_check_pipeline", side_effect=fake_pipeline):
        stream_resp = client.post(
            "/api/analyze/stream",
            json={"text": "Water boils at 100 degrees Celsius at standard sea-level pressure."},
        )
        assert stream_resp.status_code == 200
        raw_sse = stream_resp.get_data(as_text=True)
        assert '"type": "progress"' in raw_sse
        assert '"type": "result"' in raw_sse

    # Verify persisted in SQLite history
    hist_resp = client.get("/api/history")
    assert hist_resp.status_code == 200
    hist_data = hist_resp.get_json()
    assert hist_data["count"] == 1
    assert hist_data["analyses"][0]["analysis_id"] == "test-uuid-123"

    detail_resp = client.get("/api/history/test-uuid-123")
    assert detail_resp.status_code == 200
    assert detail_resp.get_json()["article_title"] == "Test Headline"

    del_resp = client.delete("/api/history/test-uuid-123")
    assert del_resp.status_code == 200
    assert client.get("/api/history/test-uuid-123").status_code == 404


    # Reject invalid model override strings
    bad_model = client.post(
        "/api/analyze",
        json={"text": "Water boils at 100 degrees Celsius.", "model": "bad model; rm -rf"},
    )
    assert bad_model.status_code == 400


def test_rate_limiter_enforces_limit(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "rate.db"),
            "RATE_LIMIT_PER_MINUTE": 2,
        }
    )
    client = app.test_client()

    client.post("/api/fetch-article", json={"url": ""})
    client.post("/api/fetch-article", json={"url": ""})
    third = client.post("/api/fetch-article", json={"url": ""})
    assert third.status_code == 429
    assert "Retry-After" in third.headers
