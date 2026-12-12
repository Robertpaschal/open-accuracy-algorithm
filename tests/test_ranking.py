from open_accuracy_algorithm import ranking
from open_accuracy_algorithm.primary import PASSAGE


def test_one_fact_cannot_be_recycled_or_overrule_source():
    claim = (1, PASSAGE, "FACTUAL_CLAIM", "VERIFIED_ACCURATE")
    repeated = ranking.eligibility(False, [claim] * 20)
    assert repeated["records"] == 1 and repeated["duplicates"] == 19
    assert "repeated_record" in repeated["reasons"]
    assert ranking.eligibility(False, [(*claim[:3], "VERIFIED_FALSE")])["unsupported"] == 1
    assert ranking.eligibility(False, [(*claim[:3], "UNVERIFIED")])["unsupported"] == 0


def test_policy_boundaries_and_order(monkeypatch):
    # Synthetic catalogue, independent of the single live pilot record.
    monkeypatch.setattr(ranking, "compare_claim", lambda text, kind: {
        "source": {"record_id": text, "release_id": text}, "result": "matches",
    })

    def group(n, articles=5, demo=False):
        return ranking.eligibility(demo, (
            (i % articles, str(i), "FACTUAL_CLAIM", "VERIFIED_ACCURATE") for i in range(n)
        ))

    assert group(19)["reasons"] == ["few_records"]
    assert group(20, 4)["reasons"] == ["few_articles"]
    assert group(20, demo=True)["reasons"] == ["sample"]
    assert group(20)["reasons"] == []
    cards = [dict(id=i, name=name, eligibility=group(n), resolved_claims=n, composite_index=score)
             for i, (name, n, score) in enumerate([
                 ("Zulu", 19, 100), ("Alpha", 20, 50), ("Beta", 21, 80), ("C", 1, 20)])]
    assert [(c["name"], c["rank"]) for c in ranking.rank_cards(cards)] == [
        ("Beta", 1), ("Alpha", 2), ("C", None), ("Zulu", None)]
