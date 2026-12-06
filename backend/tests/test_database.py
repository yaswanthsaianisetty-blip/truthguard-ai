"""Tests for SQLite database storage and history retrieval."""

from database import (
    delete_analysis,
    get_analysis_by_id,
    init_db,
    list_analyses,
    save_analysis,
)


def _sample_report(analysis_id: str, title: str, verdict: str = "MISLEADING"):
    return {
        "analysis_id": analysis_id,
        "article_title": title,
        "source_url": "https://example.org/article",
        "article_excerpt": "Sample article excerpt for database testing.",
        "analyzed_at": "2026-12-01T10:00:00+00:00",
        "summary": {
            "overall_verdict": verdict,
            "overall_assessment": "One claim was misleading due to missing context.",
            "total_claims": 1,
            "verdict_counts": {
                "SUPPORTED": 0,
                "FALSE": 0,
                "MISLEADING": 1 if verdict == "MISLEADING" else 0,
                "UNVERIFIED": 0,
                "OUTDATED": 0,
            },
        },
        "claims": [
            {
                "claim_index": 1,
                "claim_text": "Electricity prices tripled nationwide in 2025.",
                "verdict": verdict,
                "confidence_level": "Moderate Evidence Basis",
                "confidence_score": 74,
                "confidence_justification": "Grounded in 2 independent sources.",
                "explanation": "Official energy agency data shows a 12% average rise, not 200%.",
                "supporting_evidence": [],
                "contradicting_evidence": [
                    {
                        "source_id": "S1",
                        "title": "Energy Price Report",
                        "url": "https://eia.gov/report",
                        "domain": "eia.gov",
                        "snippet": "Retail electricity prices rose 12%.",
                        "published_date": "2026-02-01",
                        "credibility_tier": "tier_1",
                        "credibility_label": "Official / Government / IGO",
                    }
                ],
                "neutral_evidence": [],
            }
        ],
    }


def test_database_crud_and_search(tmp_path):
    db_file = str(tmp_path / "test_truthguard.db")
    init_db(db_file)

    r1 = save_analysis(db_file, _sample_report("id-1", "Grid Cost Surge Claim"))
    save_analysis(db_file, _sample_report("id-2", "Ocean Warming Report", verdict="SUPPORTED"))

    assert r1["analysis_id"] == "id-1"

    all_items = list_analyses(db_file)
    assert len(all_items) == 2

    filtered = list_analyses(db_file, search="Grid Cost")
    assert len(filtered) == 1
    assert filtered[0]["analysis_id"] == "id-1"

    fetched = get_analysis_by_id(db_file, "id-1")
    assert fetched is not None
    assert fetched["article_title"] == "Grid Cost Surge Claim"
    assert len(fetched["claims"]) == 1

    assert delete_analysis(db_file, "id-1") is True
    assert get_analysis_by_id(db_file, "id-1") is None
    assert delete_analysis(db_file, "id-1") is False
