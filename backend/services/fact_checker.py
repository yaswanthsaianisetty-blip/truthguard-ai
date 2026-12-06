"""Multi-stage AI Fact-Checking Agent orchestrating extraction, search, verification, and Nemotron reasoning."""

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from config import Config
from services.ai_service import AIServiceError, NemotronAIService
from services.article_extractor import ExtractedArticle, process_input
from services.search_service import (
    SearchEvidence,
    SearchProvider,
    search_evidence_for_claim,
)

VALID_VERDICTS = {"SUPPORTED", "FALSE", "MISLEADING", "UNVERIFIED", "OUTDATED"}

AI_DISCLAIMER = (
    "Disclaimer: TruthGuard AI provides automated, evidence-assisted fact-checking "
    "using NVIDIA Nemotron and live web search results. AI-generated assessments may "
    "contain errors or omissions and should not replace independent human verification "
    "or primary journalistic review."
)

ProgressCallback = Callable[[str, str, str, int, Optional[dict[str, Any]]], None]


class FactCheckReport:
    """Container helper for structured fact-checking report generation."""

    @staticmethod
    def build_verdict_counts(claims: list[dict[str, Any]]) -> dict[str, int]:
        counts = {v: 0 for v in VALID_VERDICTS}
        for claim in claims:
            verdict = claim.get("verdict", "UNVERIFIED")
            if verdict not in VALID_VERDICTS:
                verdict = "UNVERIFIED"
            counts[verdict] += 1
        return counts


def _emit(
    callback: Optional[ProgressCallback],
    stage: str,
    status: str,
    message: str,
    progress: int,
    detail: Optional[dict[str, Any]] = None,
) -> None:
    if callback is not None:
        callback(stage, status, message, progress, detail)


# ---------------------------------------------------------------------------
# STAGE 1: INPUT PROCESSING
# ---------------------------------------------------------------------------
def stage_input_processing(
    text: Optional[str] = None,
    url: Optional[str] = None,
    title: Optional[str] = None,
) -> ExtractedArticle:
    """Validate and extract readable article content from text or public URL."""
    return process_input(text=text, url=url, title=title)


# ---------------------------------------------------------------------------
# STAGE 2: CLAIM EXTRACTION AGENT (NVIDIA Nemotron)
# ---------------------------------------------------------------------------
def stage_claim_extraction(
    article: ExtractedArticle,
    ai_service: NemotronAIService,
    max_claims: Optional[int] = None,
) -> list[dict[str, Any]]:
    """
    Use NVIDIA Nemotron to extract verifiable factual claims from the article,
    filtering out opinions, rhetoric, and non-checkable statements.
    """
    limit = max_claims or Config.MAX_CLAIMS_PER_ANALYSIS
    excerpt = article.text[:14000]

    system_prompt = (
        "You are the Claim Extraction Agent of TruthGuard AI. "
        "Your job is to read an article and extract ONLY distinct, concrete, "
        "verifiable factual claims (statistics, dates, events, official actions, "
        "scientific statements, quotes attributed to public records). "
        "Rules:\n"
        "1. Ignore pure opinions, value judgments, predictions, jokes, or vague commentary.\n"
        "2. Split compound sentences so each claim tests a single clear factual assertion.\n"
        "3. Keep claims self-contained (resolve pronouns like 'it' or 'they' using context).\n"
        "4. For each claim, generate 1 or 2 concise web search queries aimed at official records, "
        "primary sources, scientific literature, or established news.\n"
        f"5. Return at most {limit} of the most important factual claims.\n"
        "Respond strictly in valid JSON with this schema:\n"
        '{"claims": [{"claim_text": "...", "category": "Politics|Health|Science|Economy|Technology|World|General", '
        '"search_queries": ["query 1", "query 2"]}], "ignored_opinions_count": 0}'
    )

    user_prompt = (
        f"Article Title: {article.title}\n"
        f"Source URL: {article.source_url or 'Pasted Text'}\n"
        f"Published Date Hint: {article.published_date or 'Unknown'}\n\n"
        f"Article Content:\n{excerpt}"
    )

    result = ai_service.chat_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        temperature=0.1,
        max_tokens=2048,
    )

    raw_claims = result.get("claims", []) if isinstance(result, dict) else []
    cleaned_claims: list[dict[str, Any]] = []
    seen_texts: set[str] = set()

    for item in raw_claims:
        if not isinstance(item, dict):
            continue
        claim_text = (item.get("claim_text") or "").strip()
        if len(claim_text) < 12:
            continue
        norm = claim_text.lower()
        if norm in seen_texts:
            continue
        seen_texts.add(norm)

        queries = [
            str(q).strip()
            for q in (item.get("search_queries") or [])
            if isinstance(q, str) and q.strip()
        ]
        if not queries:
            queries = [claim_text[:220]]

        cleaned_claims.append(
            {
                "claim_text": claim_text,
                "category": (item.get("category") or "General").strip(),
                "search_queries": queries[:2],
            }
        )
        if len(cleaned_claims) >= limit:
            break

    return cleaned_claims


# ---------------------------------------------------------------------------
# STAGE 3: WEB RESEARCH & EVIDENCE COLLECTION AGENT
# ---------------------------------------------------------------------------
def stage_web_research(
    claims: list[dict[str, Any]],
    search_provider: SearchProvider,
    progress_callback: Optional[ProgressCallback] = None,
) -> list[dict[str, Any]]:
    """Search the internet for supporting and contradicting evidence for each claim."""
    researched: list[dict[str, Any]] = []
    total = max(len(claims), 1)

    for idx, claim in enumerate(claims):
        pct = 35 + int(((idx) / total) * 25)
        _emit(
            progress_callback,
            "web_research",
            "in_progress",
            f"Searching reliable web sources for claim {idx + 1} of {len(claims)}...",
            pct,
            {"claim_index": idx + 1, "total_claims": len(claims)},
        )
        evidence = search_evidence_for_claim(
            claim_text=claim["claim_text"],
            search_queries=claim.get("search_queries"),
            provider=search_provider,
            max_sources=6,
        )
        researched.append({**claim, "evidence": evidence})

    return researched


# ---------------------------------------------------------------------------
# STAGE 4: EVIDENCE VERIFICATION & CREDIBILITY ASSESSMENT
# ---------------------------------------------------------------------------
def stage_evidence_verification(
    researched_claims: list[dict[str, Any]],
    reference_date: Optional[datetime] = None,
) -> list[dict[str, Any]]:
    """
    Evaluate collected evidence for source diversity, credibility tiers,
    publication recency, and potential staleness before AI reasoning.
    """
    now = reference_date or datetime.now(timezone.utc)
    verified_items: list[dict[str, Any]] = []

    for item in researched_claims:
        evidence: list[SearchEvidence] = item.get("evidence", [])
        unique_domains = {ev.domain for ev in evidence if ev.domain}
        tier_1_count = sum(1 for ev in evidence if ev.credibility_tier == "tier_1")
        tier_2_count = sum(1 for ev in evidence if ev.credibility_tier == "tier_2")

        dates_found = [ev.published_date for ev in evidence if ev.published_date]
        potentially_outdated_sources = 0
        for d_str in dates_found:
            try:
                year = int(d_str[:4])
                if now.year - year >= 3:
                    potentially_outdated_sources += 1
            except (ValueError, TypeError):
                continue

        verification_signals = {
            "source_count": len(evidence),
            "independent_domains": len(unique_domains),
            "tier_1_sources": tier_1_count,
            "tier_2_sources": tier_2_count,
            "dates_available": len(dates_found),
            "older_sources_count": potentially_outdated_sources,
            "has_sufficient_sources": len(evidence) >= 1,
            "has_independent_corroboration": len(unique_domains) >= 2,
        }
        verified_items.append({**item, "verification_signals": verification_signals})

    return verified_items


# ---------------------------------------------------------------------------
# STAGE 5: NVIDIA NEMOTRON REASONING & STRICT CITATION VALIDATION
# ---------------------------------------------------------------------------
def _compute_justified_confidence(
    verdict: str,
    supporting: list[dict[str, Any]],
    contradicting: list[dict[str, Any]],
    all_evidence: list[SearchEvidence],
    signals: dict[str, Any],
) -> tuple[Optional[str], Optional[int], str]:
    """
    Compute confidence level & score ONLY when justified by retrieved evidence.
    Never returns a numeric score for UNVERIFIED claims or fabricated citations.
    """
    if verdict == "UNVERIFIED" or not all_evidence:
        return (
            None,
            None,
            "Confidence score omitted because available retrieved evidence is insufficient or inconclusive.",
        )

    relevant_ev = supporting if verdict == "SUPPORTED" else (
        contradicting if verdict in {"FALSE", "OUTDATED"} else (supporting + contradicting)
    )
    if not relevant_ev:
        relevant_ev = [ev.to_dict() for ev in all_evidence]

    relevant_domains = {ev.get("domain") for ev in relevant_ev if ev.get("domain")}
    avg_weight = sum(float(ev.get("credibility_weight", 0.5)) for ev in relevant_ev) / max(
        len(relevant_ev), 1
    )

    if len(relevant_domains) == 0:
        return (
            None,
            None,
            "Confidence score omitted because no retrieved source could be directly mapped to this verdict.",
        )

    # Bounded heuristic score grounded in source count, independence, and credibility tier
    domain_factor = min(len(relevant_domains), 4) / 4.0  # 0.25 .. 1.0
    raw_score = int(round((avg_weight * 0.55 + domain_factor * 0.45) * 92))
    raw_score = max(45, min(raw_score, 94))

    if len(relevant_domains) == 1:
        raw_score = min(raw_score, 65)
        level = "Limited (Single Source)"
        justification = (
            f"Based on 1 retrieved domain ({next(iter(relevant_domains))}); "
            "independent corroboration from additional sources is recommended."
        )
    elif raw_score >= 78 and (signals.get("tier_1_sources", 0) >= 1 or len(relevant_domains) >= 3):
        level = "Strong Evidence Basis"
        justification = (
            f"Grounded in {len(relevant_domains)} independent domains including "
            f"{signals.get('tier_1_sources', 0)} tier-1 authoritative source(s)."
        )
    else:
        level = "Moderate Evidence Basis"
        justification = (
            f"Grounded in {len(relevant_domains)} independent domain(s) with "
            f"average source reliability weight {avg_weight:.2f}."
        )

    return level, raw_score, justification


def stage_ai_analysis(
    verified_claims: list[dict[str, Any]],
    article: ExtractedArticle,
    ai_service: NemotronAIService,
    reference_date: Optional[datetime] = None,
    progress_callback: Optional[ProgressCallback] = None,
) -> list[dict[str, Any]]:
    """
    Send each claim and its retrieved evidence to NVIDIA Nemotron for
    evidence-grounded verdict classification and explanation.
    """
    now = reference_date or datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    analyzed_claims: list[dict[str, Any]] = []
    total = max(len(verified_claims), 1)

    for idx, item in enumerate(verified_claims):
        pct = 65 + int(((idx) / total) * 25)
        _emit(
            progress_callback,
            "ai_analysis",
            "in_progress",
            f"Analyzing evidence with NVIDIA Nemotron for claim {idx + 1} of {len(verified_claims)}...",
            pct,
            {"claim_index": idx + 1, "total_claims": len(verified_claims)},
        )

        evidence: list[SearchEvidence] = item.get("evidence", [])
        signals: dict[str, Any] = item.get("verification_signals", {})

        # If web search returned zero evidence, never force a verdict
        if not evidence:
            analyzed_claims.append(
                {
                    "claim_index": idx + 1,
                    "claim_text": item["claim_text"],
                    "category": item.get("category", "General"),
                    "verdict": "UNVERIFIED",
                    "confidence_level": None,
                    "confidence_score": None,
                    "confidence_justification": (
                        "No reliable external web evidence was retrieved for this claim."
                    ),
                    "explanation": (
                        "Internet search returned no verifiable external sources matching this claim. "
                        "TruthGuard AI does not fabricate citations or force a verdict when evidence is missing."
                    ),
                    "missing_context": None,
                    "outdated_note": None,
                    "supporting_evidence": [],
                    "contradicting_evidence": [],
                    "neutral_evidence": [],
                    "verification_signals": signals,
                }
            )
            continue

        evidence_by_id = {ev.source_id: ev for ev in evidence}
        formatted_evidence = "\n\n".join(
            [
                (
                    f"[{ev.source_id}] Title: {ev.title}\n"
                    f"Domain: {ev.domain} | Credibility: {ev.credibility_label} ({ev.credibility_tier})\n"
                    f"Published Date: {ev.published_date or 'Not explicitly stated'}\n"
                    f"URL: {ev.url}\n"
                    f"Snippet: {ev.snippet}"
                )
                for ev in evidence
            ]
        )

        system_prompt = (
            "You are the Evidence Verification & Reasoning Agent of TruthGuard AI. "
            f"Today's date is {today_str}.\n"
            "Analyze ONE factual claim strictly against the numbered external sources provided.\n"
            "CRITICAL RULES:\n"
            "1. Choose exactly ONE verdict:\n"
            "   - SUPPORTED: Reliable retrieved evidence directly supports the claim.\n"
            "   - FALSE: Reliable retrieved evidence directly contradicts or disproves the claim.\n"
            "   - MISLEADING: The claim contains a partial truth or real figure but omits crucial context, "
            "distorts scope/causation, or cherry-picks facts.\n"
            "   - OUTDATED: The claim was accurate in the past, but newer retrieved evidence shows it is no longer current.\n"
            "   - UNVERIFIED: Retrieved evidence is insufficient, off-topic, or conflicting without clear resolution.\n"
            "2. NEVER force SUPPORTED or FALSE if evidence is weak or ambiguous — use UNVERIFIED.\n"
            "3. NEVER invent, modify, or guess URLs, titles, dates, or sources. ONLY reference source IDs "
            "(e.g., 'S1', 'S2') that appear in the provided evidence list.\n"
            "4. Distinguish established evidence in the snippets from your analytical reasoning.\n"
            "Respond strictly in valid JSON:\n"
            "{\n"
            '  "verdict": "SUPPORTED|FALSE|MISLEADING|UNVERIFIED|OUTDATED",\n'
            '  "explanation": "Clear 2-4 sentence evidence-based explanation referencing [S1], [S2] etc.",\n'
            '  "missing_context": "Optional string explaining omitted context if MISLEADING, else null",\n'
            '  "outdated_note": "Optional string explaining newer status if OUTDATED, else null",\n'
            '  "supporting_source_ids": ["S1"],\n'
            '  "contradicting_source_ids": ["S2"],\n'
            '  "neutral_source_ids": ["S3"]\n'
            "}"
        )

        user_prompt = (
            f"Article Title: {article.title}\n"
            f"Article Published Date Hint: {article.published_date or 'Unknown'}\n"
            f"Claim to Verify: {item['claim_text']}\n\n"
            f"Verification Signals: {signals}\n\n"
            f"Retrieved External Evidence:\n{formatted_evidence}"
        )

        ai_resp = ai_service.chat_json(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.1,
            max_tokens=1500,
        )

        verdict = str(ai_resp.get("verdict", "UNVERIFIED")).strip().upper()
        if verdict not in VALID_VERDICTS:
            verdict = "UNVERIFIED"

        def _map_ids(id_list: Any) -> list[dict[str, Any]]:
            mapped: list[dict[str, Any]] = []
            seen: set[str] = set()
            if not isinstance(id_list, list):
                return mapped
            for raw_id in id_list:
                sid = str(raw_id).strip().upper()
                if sid in evidence_by_id and sid not in seen:
                    seen.add(sid)
                    mapped.append(evidence_by_id[sid].to_dict())
            return mapped

        supporting = _map_ids(ai_resp.get("supporting_source_ids"))
        contradicting = _map_ids(ai_resp.get("contradicting_source_ids"))
        neutral = _map_ids(ai_resp.get("neutral_source_ids"))

        # Ensure every retrieved source appears at least in neutral if AI omitted it
        assigned_ids = {
            ev["source_id"] for ev in (supporting + contradicting + neutral)
        }
        for ev in evidence:
            if ev.source_id not in assigned_ids:
                neutral.append(ev.to_dict())

        # Anti-hallucination guard: if verdict claims SUPPORTED/FALSE/OUTDATED without any mapped sources, downgrade to UNVERIFIED
        if verdict == "SUPPORTED" and not supporting:
            if neutral:
                verdict = "UNVERIFIED"
        if verdict in {"FALSE", "OUTDATED"} and not contradicting:
            verdict = "UNVERIFIED"

        conf_level, conf_score, conf_just = _compute_justified_confidence(
            verdict=verdict,
            supporting=supporting,
            contradicting=contradicting,
            all_evidence=evidence,
            signals=signals,
        )

        analyzed_claims.append(
            {
                "claim_index": idx + 1,
                "claim_text": item["claim_text"],
                "category": item.get("category", "General"),
                "verdict": verdict,
                "confidence_level": conf_level,
                "confidence_score": conf_score,
                "confidence_justification": conf_just,
                "explanation": (ai_resp.get("explanation") or "").strip()
                or "No detailed explanation was returned.",
                "missing_context": ai_resp.get("missing_context"),
                "outdated_note": ai_resp.get("outdated_note"),
                "supporting_evidence": supporting,
                "contradicting_evidence": contradicting,
                "neutral_evidence": neutral,
                "verification_signals": signals,
            }
        )

    return analyzed_claims


# ---------------------------------------------------------------------------
# STAGE 6: FINAL STRUCTURED REPORT GENERATION
# ---------------------------------------------------------------------------
def stage_final_report(
    article: ExtractedArticle,
    analyzed_claims: list[dict[str, Any]],
    ai_service: NemotronAIService,
) -> dict[str, Any]:
    """Synthesize overall article assessment and build the final fact-checking report."""
    counts = FactCheckReport.build_verdict_counts(analyzed_claims)
    total = len(analyzed_claims)

    if total == 0:
        overall_verdict = "UNVERIFIED"
        overall_assessment = (
            "No concrete, verifiable factual claims were identified in the submitted content. "
            "The text may consist primarily of opinions, commentary, or non-factual statements."
        )
    else:
        if counts["FALSE"] > 0 and counts["FALSE"] >= counts["SUPPORTED"]:
            overall_verdict = "FALSE"
        elif counts["FALSE"] > 0 or counts["MISLEADING"] > 0:
            overall_verdict = "MISLEADING"
        elif counts["OUTDATED"] > 0 and counts["SUPPORTED"] == 0:
            overall_verdict = "OUTDATED"
        elif counts["SUPPORTED"] > 0 and counts["UNVERIFIED"] <= counts["SUPPORTED"]:
            overall_verdict = "SUPPORTED"
        else:
            overall_verdict = "UNVERIFIED"

        # Generate concise executive assessment via Nemotron grounded strictly in claim verdicts
        try:
            claims_digest = "\n".join(
                f"- Claim {c['claim_index']}: [{c['verdict']}] {c['claim_text']} -> {c['explanation']}"
                for c in analyzed_claims
            )
            synth = ai_service.chat_json(
                system_prompt=(
                    "You are generating the Executive Summary for a TruthGuard AI fact-check report. "
                    "Summarize the overall findings objectively in 2-3 sentences based strictly on the "
                    "verified claim verdicts below. Do not invent facts or new sources. "
                    'Return JSON: {"overall_assessment": "..."}'
                ),
                user_prompt=(
                    f"Article Title: {article.title}\n"
                    f"Verdict Counts: {counts}\n\n"
                    f"Claim Findings:\n{claims_digest}"
                ),
                temperature=0.15,
                max_tokens=400,
            )
            overall_assessment = (synth.get("overall_assessment") or "").strip()
        except AIServiceError:
            overall_assessment = ""

        if not overall_assessment:
            overall_assessment = (
                f"Analyzed {total} factual claim(s): {counts['SUPPORTED']} supported, "
                f"{counts['FALSE']} false, {counts['MISLEADING']} misleading, "
                f"{counts['OUTDATED']} outdated, and {counts['UNVERIFIED']} unverified."
            )

    all_urls: set[str] = set()
    tier_1_urls: set[str] = set()
    for claim in analyzed_claims:
        for ev in (
            claim.get("supporting_evidence", [])
            + claim.get("contradicting_evidence", [])
            + claim.get("neutral_evidence", [])
        ):
            u = ev.get("url")
            if u:
                all_urls.add(u)
                if ev.get("credibility_tier") == "tier_1":
                    tier_1_urls.add(u)

    return {
        "analysis_id": str(uuid.uuid4()),
        "article_title": article.title,
        "source_url": article.source_url,
        "source_domain": article.domain,
        "article_published_date": article.published_date,
        "article_excerpt": (
            article.text[:450] + ("..." if len(article.text) > 450 else "")
        ),
        "word_count": article.word_count,
        "truncated": article.truncated,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "ai_provider": getattr(ai_service, "provider", Config.get_ai_provider()),
        "model_used": ai_service.model,
        "search_provider": Config.SEARCH_PROVIDER,
        "summary": {
            "overall_verdict": overall_verdict,
            "overall_assessment": overall_assessment,
            "total_claims": total,
            "verdict_counts": counts,
            "unique_sources_consulted": len(all_urls),
            "tier_1_sources_consulted": len(tier_1_urls),
        },
        "claims": analyzed_claims,
        "disclaimer": AI_DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# FULL PIPELINE ORCHESTRATOR
# ---------------------------------------------------------------------------
def run_fact_check_pipeline(
    text: Optional[str] = None,
    url: Optional[str] = None,
    title: Optional[str] = None,
    model: Optional[str] = None,
    ai_service: Optional[NemotronAIService] = None,
    search_provider: Optional[SearchProvider] = None,
    progress_callback: Optional[ProgressCallback] = None,
) -> dict[str, Any]:
    """Execute the complete 6-step TruthGuard AI fact-checking workflow."""
    active_ai = ai_service or NemotronAIService(model=model)
    from services.search_service import get_search_provider

    active_search = search_provider or get_search_provider()

    # Step 1: Input Processing
    _emit(
        progress_callback,
        "input_processing",
        "in_progress",
        "Validating input and extracting readable article content...",
        10,
    )
    article = stage_input_processing(text=text, url=url, title=title)
    _emit(
        progress_callback,
        "input_processing",
        "done",
        f"Processed '{article.title}' ({article.word_count} words).",
        18,
    )

    # Step 2: Claim Extraction
    _emit(
        progress_callback,
        "claim_extraction",
        "in_progress",
        "Extracting verifiable factual claims with NVIDIA Nemotron...",
        25,
    )
    claims = stage_claim_extraction(article=article, ai_service=active_ai)
    _emit(
        progress_callback,
        "claim_extraction",
        "done",
        f"Identified {len(claims)} verifiable factual claim(s).",
        34,
    )

    if not claims:
        _emit(
            progress_callback,
            "final_report",
            "in_progress",
            "No verifiable factual claims detected; compiling report...",
            92,
        )
        report = stage_final_report(article=article, analyzed_claims=[], ai_service=active_ai)
        _emit(
            progress_callback,
            "final_report",
            "done",
            "Fact-checking report completed.",
            100,
        )
        return report

    # Step 3: Web Research
    researched = stage_web_research(
        claims=claims,
        search_provider=active_search,
        progress_callback=progress_callback,
    )
    _emit(
        progress_callback,
        "web_research",
        "done",
        f"Collected external web evidence for {len(researched)} claim(s).",
        60,
    )

    # Step 4: Evidence Verification
    _emit(
        progress_callback,
        "evidence_verification",
        "in_progress",
        "Evaluating source credibility, independence, and publication recency...",
        63,
    )
    verified = stage_evidence_verification(researched_claims=researched)
    _emit(
        progress_callback,
        "evidence_verification",
        "done",
        "Completed source credibility and recency cross-checks.",
        65,
    )

    # Step 5: NVIDIA Nemotron Analysis
    analyzed = stage_ai_analysis(
        verified_claims=verified,
        article=article,
        ai_service=active_ai,
        progress_callback=progress_callback,
    )
    _emit(
        progress_callback,
        "ai_analysis",
        "done",
        "Completed evidence-grounded claim verification.",
        90,
    )

    # Step 6: Final Report
    _emit(
        progress_callback,
        "final_report",
        "in_progress",
        "Generating structured fact-checking report...",
        95,
    )
    report = stage_final_report(
        article=article,
        analyzed_claims=analyzed,
        ai_service=active_ai,
    )
    _emit(
        progress_callback,
        "final_report",
        "done",
        "Fact-checking report ready.",
        100,
    )

    return report
