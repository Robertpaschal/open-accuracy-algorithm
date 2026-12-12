"""Multi-model consensus aggregation and DISPUTED_SPLIT quorum rules."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

VALID_VERDICTS = {
    "VERIFIED_ACCURATE",
    "MISLEADING_CONTEXT",
    "VERIFIED_FALSE",
    "UNVERIFIED",
}

# Two-thirds supermajority threshold (2/3 = 0.667 passes; 1/2 = 0.50 and 1/3 = 0.333 trigger DISPUTED_SPLIT)
CONSENSUS_QUORUM_THRESHOLD = 0.66


@dataclass(frozen=True)
class ModelVote:
    provider_name: str
    model_name: str
    verdict: str
    confidence: float
    reasoning: str
    citations: list[dict[str, str]] = field(default_factory=list)


@dataclass(frozen=True)
class ConsensusResult:
    aggregate_verdict: str
    consensus_agreement: float
    summary_reasoning: str
    citations: list[dict[str, str]]


def aggregate_votes(
    votes: list[ModelVote],
    quorum_threshold: float = CONSENSUS_QUORUM_THRESHOLD,
) -> ConsensusResult:
    """
    Aggregate independent model judgments into a single auditable consensus verdict.
    If >= 2 models participate and the plurality agreement is below `quorum_threshold`
    (default 67%), the claim is explicitly flagged as DISPUTED_SPLIT so disagreement
    is never hidden behind false certainty.
    """
    if not votes:
        return ConsensusResult(
            aggregate_verdict="UNVERIFIED",
            consensus_agreement=0.0,
            summary_reasoning="No verification models returned a judgment.",
            citations=[],
        )

    counts = Counter(v.verdict for v in votes)
    top_verdict, top_count = counts.most_common(1)[0]
    agreement = round(top_count / len(votes), 3)

    if len(votes) >= 2 and agreement < quorum_threshold:
        aggregate_verdict = "DISPUTED_SPLIT"
    else:
        aggregate_verdict = top_verdict

    seen_keys: set[str] = set()
    citations: list[dict[str, str]] = []
    for v in votes:
        for c in v.citations:
            key = (c.get("url") or c.get("title") or "").strip().lower()
            if key and key not in seen_keys:
                seen_keys.add(key)
                citations.append(
                    {
                        "title": str(c.get("title", "Reference")),
                        "url": str(c.get("url", "")),
                        "source_type": str(c.get("source_type", "Primary Source")),
                    }
                )

    if aggregate_verdict == "DISPUTED_SPLIT":
        breakdown = ", ".join(f"{v.model_name}: {v.verdict}" for v in votes)
        summary = (
            f"Ensemble disagreement ({int(agreement * 100)}% agreement) — {breakdown}. "
            f"Flagged for public audit and next temporal cycle."
        )
    else:
        lead = next((v for v in votes if v.verdict == aggregate_verdict), votes[0])
        summary = lead.reasoning

    return ConsensusResult(
        aggregate_verdict=aggregate_verdict,
        consensus_agreement=agreement,
        summary_reasoning=summary,
        citations=citations,
    )
