import hashlib

import pytest

from open_accuracy_algorithm.primary import census_record, compare_claim


def test_release_matches_exact_quantity_and_date():
    record = census_record()
    assert record.count == 331449281
    assert record.passage_sha256 == hashlib.sha256(record.passage.encode()).hexdigest()
    assert compare_claim(record.passage, "FACTUAL_CLAIM")["result"] == "matches"
    assert compare_claim("On April 1, 2020, the U.S. resident population was 331449281.",
                         "FACTUAL_CLAIM")["result"] == "matches"
    result = compare_claim("The US resident population on April 1, 2020 was 331,449,282.", "FACTUAL_CLAIM")
    assert result["result"] == "conflicts"
    assert result["claimed_count"] == record.count + 1


@pytest.mark.parametrize("text", [
    "The US resident population on April 1, 2021 was 331,449,281.",
    "The US resident population on April 1, 2020 was not 331,449,281.",
    "The US resident population on April 1, 2020 was 331,449,281 or higher.",
    "The US resident population on April 1, 2020 was 331.4 million.",
    "The US resident population on April 1, 2020 was 331,44,9281.",
    "The US resident population on April 1, 2020 was 331,449,281. Another claim.",
    "The US voting population on April 1, 2020 was 331,449,281.",
    "The resident population of Canada on April 1, 2020 was 331,449,281.",
])
def test_out_of_scope_claims_abstain(text):
    assert compare_claim(text, "FACTUAL_CLAIM") is None


def test_nonfactual_claims_abstain():
    for kind in ("PREDICTION", "OPINION"):
        assert compare_claim(census_record().passage, kind) is None


def test_table_totals_and_release_independence():
    from open_accuracy_algorithm.primary import census_records
    from open_accuracy_algorithm.ranking import eligibility

    national, *rows = census_records()
    assert len(rows) == 52
    assert len({r.record_id for r in rows}) == len({r.area for r in rows}) == 52
    assert sum(r.count for r in rows if r.area != "Puerto Rico") == national.count
    assert sum(r.count for r in rows) == 334735155
    claims = []
    for i, row in enumerate(rows):
        assert row.passage_sha256 == hashlib.sha256(row.passage.encode()).hexdigest()
        sentence = f"The 2020 U.S. Census recorded a resident population of {row.count:,} in {row.area} on April 1, 2020."
        assert compare_claim(sentence, "FACTUAL_CLAIM")["result"] == "matches"
        altered = sentence.replace(f"{row.count:,}", str(row.count + 1))
        assert compare_claim(altered, "FACTUAL_CLAIM")["result"] == "conflicts"
        assert compare_claim(sentence, "OPINION") is None
        claims.append((i, sentence, "FACTUAL_CLAIM", "VERIFIED_ACCURATE"))
    policy = eligibility(False, claims)
    assert policy["facts"] == 52 and policy["records"] == 1
    assert policy["reasons"] == ["few_records"]


@pytest.mark.parametrize("change", ["New York City", "Washington County", "Georgia or Florida", "Canada"])
def test_ambiguous_or_unsupported_locations(change):
    text = f"The 2020 US Census recorded a resident population of 100 in {change} on April 1, 2020."
    assert compare_claim(text, "FACTUAL_CLAIM") is None
