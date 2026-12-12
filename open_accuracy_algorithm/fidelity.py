"""Deterministic headline-vs-body fidelity analyzer."""

from __future__ import annotations

import re

_HEADLINE_SENSATIONAL_RE = re.compile(
    r"\b(destroys|slams|crushes|obliterates|proves|100%|always|never|shocking|secretly|collapses|catastrophic|bombshell|total wipeout|guarantees)\b",
    re.IGNORECASE,
)
_BODY_CAVEAT_RE = re.compile(
    r"\b(preliminary|small sample|may|might|could|unclear|unconfirmed|still under review|spokesperson denied|no direct proof|however|caveat|limited to|estimated)\b",
    re.IGNORECASE,
)


def score_headline_fidelity_deterministic(headline: str, body_text: str) -> tuple[float, str]:
    """
    Deterministic, auditable headline-vs-body alignment score (0–100).
    Penalizes sensational absolutist framing in headlines when the article body
    introduces qualifying caveats or omits headline numbers.
    """
    score = 94.0
    notes: list[str] = []

    sensational_hits = _HEADLINE_SENSATIONAL_RE.findall(headline)
    body_caveats = _BODY_CAVEAT_RE.findall(body_text)

    if sensational_hits:
        penalty = min(38.0, 18.0 * len(set(h.lower() for h in sensational_hits)))
        score -= penalty
        notes.append(
            f"Headline uses absolutist/sensational phrasing ({', '.join(sorted(set(sensational_hits)))})."
        )

    if sensational_hits and body_caveats:
        score -= 14.0
        notes.append(
            f"Body text introduces qualifying caveats ({', '.join(sorted(set(c.lower() for c in body_caveats[:3])))}), creating a headline-vs-body fidelity gap."
        )

    if headline.isupper() or headline.count("!") >= 1:
        score -= 10.0
        notes.append("Emphatic punctuation/casing in headline signals promotional framing.")

    headline_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", headline))
    body_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?\b", body_text))
    missing_nums = headline_nums - body_nums
    if missing_nums:
        score -= 18.0
        notes.append(
            f"Headline cites figure(s) ({', '.join(sorted(missing_nums))}) not substantiated in the body text."
        )

    score = round(max(12.0, min(100.0, score)), 1)
    if not notes:
        return score, "Headline tone and quantitative claims align closely with the supporting body text."
    return score, " ".join(notes)
