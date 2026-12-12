"""Classify public references without making network requests."""

from collections.abc import Iterable
from typing import Literal
from urllib.parse import urlsplit

EvidenceStatus = Literal["sample", "heuristic", "opinion", "uncited", "model_references"]


def evidence_status(claim_type: str, is_demo: bool, providers: Iterable[str], has_links: bool) -> EvidenceStatus:
    if claim_type == "OPINION":
        return "opinion"
    if is_demo:
        return "sample"
    if "demo-heuristic" in providers:
        return "heuristic"
    return "model_references" if has_links else "uncited"


def is_reference_url(url: object) -> bool:
    if not isinstance(url, str) or any(c.isspace() or ord(c) < 32 for c in url):
        return False
    try:
        parsed = urlsplit(url)
        return (parsed.scheme in {"http", "https"} and bool(parsed.hostname)
                and parsed.username is None and parsed.port != 0)
    except ValueError:
        return False
