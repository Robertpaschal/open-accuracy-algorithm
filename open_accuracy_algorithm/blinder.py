"""Deterministic outlet & journalist blinding firewall with leak validation."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class BlindingResult:
    original_text: str
    blinded_text: str
    blinded_hash: str
    redactions_applied: list[str]
    leak_check_passed: bool
    leaked_tokens: list[str]


_URL_RE = re.compile(r"https?://[^\s)\]]+|www\.[^\s)\]]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_HANDLE_RE = re.compile(r"(?<!\w)@[A-Za-z0-9_]{2,32}\b")


def _strip_leading_article(name: str) -> str:
    cleaned = name.strip()
    if cleaned.lower().startswith("the "):
        return cleaned[4:].strip()
    return cleaned


def blind_claim_text(
    text: str,
    outlet_name: str | None = None,
    outlet_domain: str | None = None,
    journalist_name: str | None = None,
    extra_redactions: list[str] | None = None,
) -> BlindingResult:
    """
    Strip identifying outlet names, domains, journalist names, URLs, emails,
    and social handles so verification models evaluate claims strictly on
    empirical evidence without brand or author anchoring.
    """
    blinded = text.strip()
    redactions_applied: list[str] = []
    forbidden_tokens: list[str] = []

    if _URL_RE.search(blinded):
        blinded = _URL_RE.sub("[URL_REDACTED]", blinded)
        redactions_applied.append("url")
    if _EMAIL_RE.search(blinded):
        blinded = _EMAIL_RE.sub("[EMAIL_REDACTED]", blinded)
        redactions_applied.append("email")
    if _HANDLE_RE.search(blinded):
        blinded = _HANDLE_RE.sub("[HANDLE_REDACTED]", blinded)
        redactions_applied.append("social_handle")

    outlet_variants: list[str] = []
    if outlet_name and outlet_name.strip():
        full_outlet = outlet_name.strip()
        outlet_variants.append(full_outlet)
        short_outlet = _strip_leading_article(full_outlet)
        if short_outlet and short_outlet.lower() != full_outlet.lower():
            outlet_variants.append(short_outlet)
    if outlet_domain and outlet_domain.strip():
        dom = (
            outlet_domain.strip()
            .lower()
            .removeprefix("https://")
            .removeprefix("http://")
            .removeprefix("www.")
            .split("/")[0]
        )
        if dom:
            outlet_variants.append(dom)
            stem = dom.split(".")[0]
            if len(stem) >= 4:
                outlet_variants.append(stem)

    for variant in sorted(set(outlet_variants), key=len, reverse=True):
        pattern = re.compile(rf"(?<!\w){re.escape(variant)}(?!\w)", re.IGNORECASE)
        if pattern.search(blinded):
            blinded = pattern.sub("[OUTLET_REDACTED]", blinded)
            redactions_applied.append(f"outlet:{variant}")
        if len(variant) >= 4:
            forbidden_tokens.append(variant)

    journalist_variants: list[str] = []
    if journalist_name and journalist_name.strip():
        full_author = journalist_name.strip()
        journalist_variants.append(full_author)
        parts = [p for p in re.split(r"\s+", full_author) if len(p) >= 4]
        if len(parts) >= 2:
            journalist_variants.append(parts[-1])

    for variant in sorted(set(journalist_variants), key=len, reverse=True):
        pattern = re.compile(rf"(?<!\w){re.escape(variant)}(?!\w)", re.IGNORECASE)
        if pattern.search(blinded):
            blinded = pattern.sub("[AUTHOR_REDACTED]", blinded)
            redactions_applied.append(f"author:{variant}")
        if len(variant) >= 4:
            forbidden_tokens.append(variant)

    for token in extra_redactions or []:
        tok = token.strip()
        if not tok:
            continue
        pattern = re.compile(rf"(?<!\w){re.escape(tok)}(?!\w)", re.IGNORECASE)
        if pattern.search(blinded):
            blinded = pattern.sub("[ENTITY_REDACTED]", blinded)
            redactions_applied.append(f"entity:{tok}")
        if len(tok) >= 4:
            forbidden_tokens.append(tok)

    blinded = re.sub(r"(\[OUTLET_REDACTED\]\s*){2,}", "[OUTLET_REDACTED] ", blinded)
    blinded = re.sub(r"(\[AUTHOR_REDACTED\]\s*){2,}", "[AUTHOR_REDACTED] ", blinded)
    blinded = re.sub(r"\s{2,}", " ", blinded).strip()

    leaked_tokens: list[str] = []
    lower_blinded = blinded.lower()
    for tok in set(forbidden_tokens):
        if re.search(rf"(?<!\w){re.escape(tok.lower())}(?!\w)", lower_blinded):
            leaked_tokens.append(tok)

    blinded_hash = hashlib.sha256(blinded.encode("utf-8")).hexdigest()

    return BlindingResult(
        original_text=text,
        blinded_text=blinded,
        blinded_hash=blinded_hash,
        redactions_applied=sorted(set(redactions_applied)),
        leak_check_passed=len(leaked_tokens) == 0,
        leaked_tokens=leaked_tokens,
    )
