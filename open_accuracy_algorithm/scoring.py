"""Pure, deterministic, auditable scoring formulas for outlets and journalists."""

from __future__ import annotations

from dataclasses import dataclass

VERDICT_WEIGHTS: dict[str, float] = {
    "VERIFIED_ACCURATE": 1.0,
    "MISLEADING_CONTEXT": 0.4,
    "VERIFIED_FALSE": 0.0,
}

RESOLVED_VERDICTS = set(VERDICT_WEIGHTS.keys())

COMPOSITE_WEIGHTS: dict[str, float] = {
    "accuracy_score": 0.55,
    "correction_integrity": 0.25,
    "headline_fidelity": 0.20,
}

CORRECTION_PENALTIES: dict[str, float] = {
    "stealth_edit_detected": 25.0,
    "uncorrected_false_claim": 14.0,
    "uncorrected_misleading_claim": 6.0,
    "transparent_correction_issued": 4.0,
}


@dataclass(frozen=True)
class ClaimScoreInput:
    claim_type: str  # FACTUAL_CLAIM | PREDICTION | OPINION
    current_verdict: str
    correction_issued: bool = False


@dataclass(frozen=True)
class ArticleScoreInput:
    headline_fidelity_score: float
    correction_status: str  # NONE | TRANSPARENT_CORRECTION | STEALTH_EDIT | UNCORRECTED_ERROR


def compute_accuracy_score(claims: list[ClaimScoreInput]) -> tuple[float, int, dict[str, int]]:
    counts = {
        "VERIFIED_ACCURATE": 0,
        "MISLEADING_CONTEXT": 0,
        "VERIFIED_FALSE": 0,
        "DISPUTED_SPLIT": 0,
        "UNVERIFIED": 0,
    }
    scored_claims = [c for c in claims if c.claim_type != "OPINION"]
    for c in scored_claims:
        if c.current_verdict in counts:
            counts[c.current_verdict] += 1

    resolved = [c for c in scored_claims if c.current_verdict in RESOLVED_VERDICTS]
    if not resolved:
        return 0.0, 0, counts

    weighted_sum = sum(VERDICT_WEIGHTS[c.current_verdict] for c in resolved)
    return round(100.0 * weighted_sum / len(resolved), 1), len(resolved), counts


def compute_correction_integrity(
    articles: list[ArticleScoreInput],
    claims: list[ClaimScoreInput],
) -> tuple[float, int, int]:
    score = 100.0
    stealth_edits = 0
    transparent_corrections = 0

    for art in articles:
        if art.correction_status == "STEALTH_EDIT":
            stealth_edits += 1
            score -= CORRECTION_PENALTIES["stealth_edit_detected"]
        elif art.correction_status == "TRANSPARENT_CORRECTION":
            transparent_corrections += 1
            score -= CORRECTION_PENALTIES["transparent_correction_issued"]

    for c in claims:
        if c.claim_type == "OPINION":
            continue
        if c.current_verdict == "VERIFIED_FALSE" and not c.correction_issued:
            score -= CORRECTION_PENALTIES["uncorrected_false_claim"]
        elif c.current_verdict == "MISLEADING_CONTEXT" and not c.correction_issued:
            score -= CORRECTION_PENALTIES["uncorrected_misleading_claim"]

    return round(max(0.0, min(100.0, score)), 1), stealth_edits, transparent_corrections


def compute_headline_fidelity(articles: list[ArticleScoreInput]) -> float:
    if not articles:
        return 100.0
    return round(sum(a.headline_fidelity_score for a in articles) / len(articles), 1)


def compute_composite_index(
    accuracy_score: float,
    correction_integrity: float,
    headline_fidelity: float,
    resolved_count: int,
) -> float:
    if resolved_count == 0:
        return round(0.55 * correction_integrity + 0.45 * headline_fidelity, 1)
    return round(
        COMPOSITE_WEIGHTS["accuracy_score"] * accuracy_score
        + COMPOSITE_WEIGHTS["correction_integrity"] * correction_integrity
        + COMPOSITE_WEIGHTS["headline_fidelity"] * headline_fidelity,
        1,
    )
