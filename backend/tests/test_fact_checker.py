"""Tests for the 6-stage AI Fact-Checking Agent pipeline and anti-hallucination guards."""

from unittest.mock import MagicMock

from services.fact_checker import VALID_VERDICTS, run_fact_check_pipeline
from services.search_service import SearchEvidence


class FakeSearchProvider:
    def __init__(self, mapping):
        self.mapping = mapping

    def search(self, query, max_results=6, search_depth="advanced", topic="general"):
        for key, results in self.mapping.items():
            if key in query.lower():
                return results
        return []


def test_pipeline_verifies_claims_and_filters_hallucinated_citations():
    mock_ai = MagicMock()
    mock_ai.model = "nvidia/llama-3.3-nemotron-super-49b-v1.5"

    # 1) Claim extraction response, 2) Claim 1 analysis, 3) Claim 2 analysis (skipped if 0 evidence), 4) Summary
    mock_ai.chat_json.side_effect = [
        {
            "claims": [
                {
                    "claim_text": "NASA's James Webb Space Telescope launched in December 2021.",
                    "category": "Science",
                    "search_queries": ["James Webb Space Telescope launch date NASA"],
                },
                {
                    "claim_text": "A secret moon base was opened in 2024 by Atlantis.",
                    "category": "General",
                    "search_queries": ["secret moon base opened 2024 atlantis"],
                },
            ]
        },
        {
            "verdict": "SUPPORTED",
            "explanation": "NASA confirmed JWST launched on December 25, 2021 [S1].",
            "supporting_source_ids": ["S1", "S99_INVENTED"],
            "contradicting_source_ids": [],
            "neutral_source_ids": [],
        },
        {
            "overall_assessment": "One scientific claim is supported by NASA records; the second claim could not be verified."
        },
    ]

    fake_search = FakeSearchProvider(
        {
            "james webb": [
                SearchEvidence(
                    source_id="S1",
                    title="Webb Launch - NASA Science",
                    url="https://science.nasa.gov/mission/webb/",
                    domain="science.nasa.gov",
                    snippet="The James Webb Space Telescope launched on Dec. 25, 2021.",
                    published_date="2021-12-25",
                    relevance_score=0.98,
                    credibility_tier="tier_1",
                    credibility_label="Official / Government / IGO",
                    credibility_weight=0.95,
                )
            ]
        }
    )

    events = []
    report = run_fact_check_pipeline(
        text=(
            "NASA's James Webb Space Telescope launched in December 2021. "
            "Meanwhile, rumors claim a secret moon base was opened in 2024 by Atlantis."
        ),
        title="Space Updates",
        ai_service=mock_ai,
        search_provider=fake_search,
        progress_callback=lambda stage, status, msg, pct, detail: events.append(
            (stage, status, pct)
        ),
    )

    assert len(events) >= 6
    assert report["summary"]["total_claims"] == 2
    assert report["summary"]["verdict_counts"]["SUPPORTED"] == 1
    assert report["summary"]["verdict_counts"]["UNVERIFIED"] == 1

    c1, c2 = report["claims"]
    assert c1["verdict"] == "SUPPORTED"
    # Invented S99_INVENTED must be stripped out!
    assert len(c1["supporting_evidence"]) == 1
    assert c1["supporting_evidence"][0]["url"] == "https://science.nasa.gov/mission/webb/"
    assert c1["confidence_score"] is not None

    # Zero-evidence claim must stay UNVERIFIED with no numeric confidence score
    assert c2["verdict"] == "UNVERIFIED"
    assert c2["confidence_score"] is None
    assert "disclaimer" in report


def test_pipeline_downgrades_unsupported_verdict_if_no_citations_mapped():
    mock_ai = MagicMock()
    mock_ai.model = "nvidia/llama-3.3-nemotron-super-49b-v1.5"
    mock_ai.chat_json.side_effect = [
        {
            "claims": [
                {
                    "claim_text": "Global CO2 emissions fell by 50% in 2025.",
                    "category": "Science",
                    "search_queries": ["global CO2 emissions 2025"],
                }
            ]
        },
        {
            "verdict": "FALSE",
            "explanation": "No matching source ID was cited.",
            "supporting_source_ids": [],
            "contradicting_source_ids": ["S99"],  # Invalid ID only
            "neutral_source_ids": [],
        },
        {"overall_assessment": "Insufficient directly mapped evidence."},
    ]

    fake_search = FakeSearchProvider(
        {
            "co2": [
                SearchEvidence(
                    source_id="S1",
                    title="IEA Emissions Update",
                    url="https://iea.org/emissions",
                    domain="iea.org",
                    snippet="Global CO2 emissions plateaued.",
                    published_date="2026-03-01",
                    relevance_score=0.8,
                    credibility_tier="tier_2",
                    credibility_label="Nonprofit / Institutional (.org)",
                    credibility_weight=0.7,
                )
            ]
        }
    )

    report = run_fact_check_pipeline(
        text="A viral post states that global CO2 emissions fell by 50% in 2025.",
        ai_service=mock_ai,
        search_provider=fake_search,
    )

    claim = report["claims"][0]
    assert claim["verdict"] in VALID_VERDICTS
    assert claim["verdict"] == "UNVERIFIED"
    assert claim["confidence_score"] is None
