"""SQLite persistence layer for TruthGuard AI analysis history."""

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Generator, Optional


@contextmanager
def _get_connection(db_path: str) -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str) -> None:
    """Create SQLite tables if they do not exist."""
    with _get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                article_title TEXT NOT NULL,
                source_url TEXT,
                article_excerpt TEXT NOT NULL,
                overall_verdict TEXT NOT NULL,
                overall_assessment TEXT NOT NULL,
                total_claims INTEGER NOT NULL DEFAULT 0,
                supported_count INTEGER NOT NULL DEFAULT 0,
                false_count INTEGER NOT NULL DEFAULT 0,
                misleading_count INTEGER NOT NULL DEFAULT 0,
                unverified_count INTEGER NOT NULL DEFAULT 0,
                outdated_count INTEGER NOT NULL DEFAULT 0,
                report_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                analysis_id TEXT NOT NULL,
                claim_index INTEGER NOT NULL,
                claim_text TEXT NOT NULL,
                verdict TEXT NOT NULL,
                confidence_level TEXT,
                confidence_score INTEGER,
                confidence_justification TEXT,
                explanation TEXT NOT NULL,
                supporting_evidence_json TEXT NOT NULL,
                contradicting_evidence_json TEXT NOT NULL,
                evidence_links_json TEXT NOT NULL,
                FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_analyses_created_at
                ON analyses(created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_claims_analysis_id
                ON claims(analysis_id);
            """
        )


def save_analysis(db_path: str, report: dict[str, Any]) -> dict[str, Any]:
    """Persist a completed fact-checking report and its claims into SQLite."""
    analysis_id = report.get("analysis_id") or str(uuid.uuid4())
    created_at = report.get("analyzed_at") or datetime.now(timezone.utc).isoformat()
    report["analysis_id"] = analysis_id
    report["analyzed_at"] = created_at

    summary = report.get("summary", {})
    counts = summary.get("verdict_counts", {})
    claims = report.get("claims", [])

    with _get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO analyses (
                id, article_title, source_url, article_excerpt,
                overall_verdict, overall_assessment,
                total_claims, supported_count, false_count,
                misleading_count, unverified_count, outdated_count,
                report_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                analysis_id,
                report.get("article_title") or "Untitled Article",
                report.get("source_url"),
                report.get("article_excerpt", ""),
                summary.get("overall_verdict", "UNVERIFIED"),
                summary.get("overall_assessment", ""),
                int(summary.get("total_claims", len(claims))),
                int(counts.get("SUPPORTED", 0)),
                int(counts.get("FALSE", 0)),
                int(counts.get("MISLEADING", 0)),
                int(counts.get("UNVERIFIED", 0)),
                int(counts.get("OUTDATED", 0)),
                json.dumps(report, ensure_ascii=False),
                created_at,
            ),
        )

        for idx, claim in enumerate(claims):
            supporting = claim.get("supporting_evidence", [])
            contradicting = claim.get("contradicting_evidence", [])
            links = sorted(
                {
                    ev.get("url")
                    for ev in (supporting + contradicting + claim.get("neutral_evidence", []))
                    if ev.get("url")
                }
            )
            conn.execute(
                """
                INSERT INTO claims (
                    analysis_id, claim_index, claim_text, verdict,
                    confidence_level, confidence_score, confidence_justification,
                    explanation, supporting_evidence_json,
                    contradicting_evidence_json, evidence_links_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    analysis_id,
                    idx,
                    claim.get("claim_text", ""),
                    claim.get("verdict", "UNVERIFIED"),
                    claim.get("confidence_level"),
                    claim.get("confidence_score"),
                    claim.get("confidence_justification"),
                    claim.get("explanation", ""),
                    json.dumps(supporting, ensure_ascii=False),
                    json.dumps(contradicting, ensure_ascii=False),
                    json.dumps(links, ensure_ascii=False),
                ),
            )

    return report


def list_analyses(
    db_path: str, limit: int = 50, offset: int = 0, search: str = ""
) -> list[dict[str, Any]]:
    """Return summary metadata for past analyses ordered newest first."""
    with _get_connection(db_path) as conn:
        if search.strip():
            like = f"%{search.strip()}%"
            rows = conn.execute(
                """
                SELECT id, article_title, source_url, article_excerpt,
                       overall_verdict, overall_assessment, total_claims,
                       supported_count, false_count, misleading_count,
                       unverified_count, outdated_count, created_at
                FROM analyses
                WHERE article_title LIKE ? OR source_url LIKE ? OR overall_assessment LIKE ?
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (like, like, like, limit, offset),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, article_title, source_url, article_excerpt,
                       overall_verdict, overall_assessment, total_claims,
                       supported_count, false_count, misleading_count,
                       unverified_count, outdated_count, created_at
                FROM analyses
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            ).fetchall()

    results = []
    for row in rows:
        results.append(
            {
                "analysis_id": row["id"],
                "article_title": row["article_title"],
                "source_url": row["source_url"],
                "article_excerpt": row["article_excerpt"],
                "overall_verdict": row["overall_verdict"],
                "overall_assessment": row["overall_assessment"],
                "total_claims": row["total_claims"],
                "verdict_counts": {
                    "SUPPORTED": row["supported_count"],
                    "FALSE": row["false_count"],
                    "MISLEADING": row["misleading_count"],
                    "UNVERIFIED": row["unverified_count"],
                    "OUTDATED": row["outdated_count"],
                },
                "analyzed_at": row["created_at"],
            }
        )
    return results


def get_analysis_by_id(db_path: str, analysis_id: str) -> Optional[dict[str, Any]]:
    """Fetch a complete stored fact-checking report by ID."""
    with _get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT report_json FROM analyses WHERE id = ?", (analysis_id,)
        ).fetchone()
    if not row:
        return None
    return json.loads(row["report_json"])


def delete_analysis(db_path: str, analysis_id: str) -> bool:
    """Delete an analysis report and its associated claims."""
    with _get_connection(db_path) as conn:
        cursor = conn.execute("DELETE FROM analyses WHERE id = ?", (analysis_id,))
        return cursor.rowcount > 0
