"""Public rank policy. Keep diagnostic score calculations separate."""
from collections.abc import Iterable

from .primary import compare_claim
from .scoring import RESOLVED_VERDICTS

MIN_RECORDS = 20
MIN_ARTICLES = 5


def eligibility(demo: bool, claims: Iterable[tuple[int, str, str, str]]) -> dict:
    """Count distinct releases, never repeated votes or variants of one fact."""
    if type(demo) is not bool:
        raise ValueError("Expected boolean demo status")
    records, articles, releases = set(), set(), set()
    unsupported = 0
    duplicates = 0
    for article_id, text, kind, verdict in claims:
        if kind == "OPINION" or verdict not in RESOLVED_VERDICTS:
            continue
        comparison = compare_claim(text, kind)
        expected = {"matches": "VERIFIED_ACCURATE", "conflicts": "VERIFIED_FALSE"}
        if not comparison or expected[comparison["result"]] != verdict:
            unsupported += 1
            continue
        record = comparison["source"]["record_id"]
        if record in records:
            duplicates += 1
        releases.add(comparison["source"]["release_id"])
        records.add(record)
        articles.add(article_id)

    reasons = []
    if demo:
        reasons.append("sample")
    if unsupported:
        reasons.append("unsupported_verdict")
    if duplicates:
        reasons.append("repeated_record")
    if len(releases) < MIN_RECORDS:
        reasons.append("few_records")
    if len(articles) < MIN_ARTICLES:
        reasons.append("few_articles")
    return dict(policy="primary-v2", records=len(releases), facts=len(records), articles=len(articles),
                minimum_records=MIN_RECORDS, minimum_articles=MIN_ARTICLES,
                unsupported=unsupported, duplicates=duplicates, reasons=reasons)


def rank_cards(cards: list[dict]) -> list[dict]:
    def order(card):
        name = (card["name"].casefold(), card["id"])
        if card["eligibility"]["reasons"]:
            return (1, *name)
        return (0, -card["composite_index"], -card["resolved_claims"], *name)

    cards.sort(key=order)
    for position, card in enumerate(cards, 1):
        card["rank"] = None if card["eligibility"]["reasons"] else position
    return cards
