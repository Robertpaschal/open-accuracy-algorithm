from __future__ import annotations

import hashlib

import pytest

from open_accuracy_algorithm import (
    ALGORITHM_VERSION,
    ArticleScoreInput,
    ClaimScoreInput,
    ModelVote,
    aggregate_votes,
    analyze_snapshot_diff,
    blind_claim_text,
    compute_content_hash,
    compute_accuracy_score,
    compute_composite_index,
    compute_correction_integrity,
    compute_headline_fidelity,
    score_headline_fidelity_deterministic,
    verify_public_snapshot,
)


def test_blinding_and_leak_check():
    res = blind_claim_text(
        "Elena Rostova reported for The Meridian Chronicle (https://meridianchronicle.example/a) @erostova.",
        outlet_name="The Meridian Chronicle",
        outlet_domain="meridianchronicle.example",
        journalist_name="Elena Rostova",
    )
    assert res.leak_check_passed is True
    assert "Meridian" not in res.blinded_text
    assert "Rostova" not in res.blinded_text
    assert res.blinded_hash == hashlib.sha256(res.blinded_text.encode("utf-8")).hexdigest()


def test_consensus_disputed_split():
    votes = [
        ModelVote("gemini", "g", "VERIFIED_ACCURATE", 0.9, "Supported"),
        ModelVote("anthropic", "c", "MISLEADING_CONTEXT", 0.85, "Missing context"),
        ModelVote("openai", "o", "UNVERIFIED", 0.7, "Unverified"),
    ]
    res = aggregate_votes(votes)
    assert res.aggregate_verdict == "DISPUTED_SPLIT"
    assert res.consensus_agreement < 0.67


@pytest.fixture
def honest_snapshot():
    blinded = "Federal filings show solar output grew 24%."
    bhash = hashlib.sha256(blinded.encode("utf-8")).hexdigest()

    articles = [ArticleScoreInput(headline_fidelity_score=90.0, correction_status="NONE")]
    claims = [ClaimScoreInput(claim_type="FACTUAL_CLAIM", current_verdict="VERIFIED_ACCURATE")]
    acc, resolved, counts = compute_accuracy_score(claims)
    corr, _, _ = compute_correction_integrity(articles, claims)
    fid = compute_headline_fidelity(articles)
    comp = compute_composite_index(acc, corr, fid, resolved)

    return {
        "algorithm_version": ALGORITHM_VERSION,
        "journalists": [],
        "outlets": [
            {
                "slug": "test-outlet", "name": "Test Outlet", "domain": "test.example", "id": 1, "rank": None,
                "is_demo": False,
                "eligibility": {"policy": "primary-v2", "facts": 0, "records": 0, "articles": 0,
                                "minimum_records": 20, "minimum_articles": 5,
                                "unsupported": 1, "duplicates": 0,
                                "reasons": ["unsupported_verdict", "few_records", "few_articles"]},
                "resolved_claims": resolved, "verdict_counts": counts, "total_articles": 1,
                "total_claims": 1, "stealth_edits": 0, "transparent_corrections": 0,
                "accuracy_score": acc,
                "correction_integrity": corr,
                "headline_fidelity": fid,
                "composite_index": comp,
            }
        ],
        "articles": [
            {
                "id": 2, "is_demo": False, "outlet_id": 1, "journalist_id": None, "claims_count": 1,
                "outlet_slug": "test-outlet", "headline_fidelity_score": 90.0, "correction_status": "NONE",
                "snapshots": [{"id": 1, "headline": "Solar", "body_text": blinded,
                               "content_hash": compute_content_hash("Solar", blinded)}],
            }
        ],
        "claims": [
            {
                "id": 1,
                "outlet_slug": "test-outlet",
                "article_id": 2, "outlet_id": 1, "journalist_id": None,
                "consensus_agreement": 1.0, "latest_horizon": "T+0",
                "claim_type": "FACTUAL_CLAIM",
                "current_verdict": "VERIFIED_ACCURATE",
                "correction_issued": False,
                "original_text": blinded, "blinded_text": blinded,
                "blinded_hash": bhash,
                "verification_runs": [
                    {
                        "evidence": [], "evidence_status": "uncited",
                        "id": 10, "horizon": "T+0", "executed_at": "2026-01-01T12:00:00Z",
                        "blinded_input_hash": bhash, "blinded_input_text": blinded,
                        "leak_check_passed": True, "consensus_agreement": 1.0,
                        "aggregate_verdict": "VERIFIED_ACCURATE",
                        "judgments": [
                            {"id": 1, "provider_name": "gemini", "model_name": "g", "verdict": "VERIFIED_ACCURATE", "confidence": 0.9, "reasoning": "ok", "citations": []},
                            {"id": 2, "provider_name": "openai", "model_name": "o", "verdict": "VERIFIED_ACCURATE", "confidence": 0.85, "reasoning": "ok", "citations": []},
                        ],
                    }
                ],
            }
        ],
    }


def test_reproducibility_catches_tampering(honest_snapshot):
    report_ok = verify_public_snapshot(honest_snapshot, algorithm_version=ALGORITHM_VERSION)
    assert report_ok.verified is True
    assert len(report_ok.discrepancies) == 0

    # Tamper with the published composite score by +5 points -> verifier MUST catch it!
    tampered = {**honest_snapshot, "outlets": [{**honest_snapshot["outlets"][0], "composite_index": 50.0}]}
    report_bad = verify_public_snapshot(tampered, algorithm_version=ALGORITHM_VERSION)
    assert report_bad.verified is False
    assert any(d.field == "composite_index" for d in report_bad.discrepancies)


def test_diff_and_headline_fidelity():
    diff = analyze_snapshot_diff("Old 100% Claim", "Body 100%", "New Softer Claim", "Body changed silently")
    assert diff.is_stealth_edit is True

    score, notes = score_headline_fidelity_deterministic(
        "SHOCKING: Study Proves 100% Collapse!",
        "Preliminary data may suggest a small 3% decline, however findings remain unconfirmed.",
    )
    assert score < 60.0
    assert "sensational" in notes.lower()


@pytest.mark.parametrize("data", [None, {}, [], {"outlets": []}, {"outlets": [None]}])
def test_empty_or_malformed_snapshot_fails(data):
    assert not verify_public_snapshot(data).verified


@pytest.mark.parametrize(("path", "value"), [
    (("algorithm_version",), "unsupported"),
    (("outlets", 0, "composite_index"), 98.1),
    (("outlets", 0, "accuracy_score"), float("nan")),
    (("outlets", 0, "rank"), 2),
    (("outlets", 0, "eligibility", "records"), 20),
    (("articles", 0, "snapshots", 0, "body_text"), "Edited"),
    (("claims", 0, "original_text"), "Unrelated content"),
    (("claims", 0, "outlet_id"), 33),
    (("claims", 0, "current_verdict"), "VERIFIED_FALSE"),
    (("claims", 0, "verification_runs"), []),
    (("claims", 0, "verification_runs", 0, "judgments"), []),
    (("claims", 0, "verification_runs", 0, "blinded_input_hash"), "bad"),
    (("claims", 0, "verification_runs", 0, "consensus_agreement"), 0.8),
    (("claims", 0, "verification_runs", 0, "leak_check_passed"), False),
])
def test_inconsistent_ledger_fails(honest_snapshot, path, value):
    record = honest_snapshot
    for key in path[:-1]:
        record = record[key]
    record[path[-1]] = value
    report = verify_public_snapshot(honest_snapshot)
    assert not report.verified and report.discrepancies


@pytest.mark.parametrize("notice", ["Correction:", "Editor's note:", "Clarification:", "Retraction:"])
def test_notice_followed_by_whitespace(notice):
    diff = analyze_snapshot_diff("Old", "42 records", "New", f"{notice} 43 records")
    assert diff.has_correction_notice and not diff.is_stealth_edit


def test_run_evidence_must_match_model_citations(honest_snapshot):
    run = honest_snapshot["claims"][0]["verification_runs"][0]
    link = {"url": "https://example.org/report", "source_type": "Report", "title": "Report"}
    run.update(evidence=[link], evidence_status="model_references")
    assert not verify_public_snapshot(honest_snapshot).verified
    for vote in run["judgments"]:
        vote["citations"] = [link]
    assert verify_public_snapshot(honest_snapshot).verified
    honest_snapshot["outlets"][0]["eligibility"]["reasons"].insert(0, "sample")
    run["evidence_status"] = "sample"
    assert not verify_public_snapshot(honest_snapshot).verified


def test_sample_cannot_present_model_links_as_evidence(honest_snapshot):
    honest_snapshot["articles"][0]["is_demo"] = True
    run = honest_snapshot["claims"][0]["verification_runs"][0]
    honest_snapshot["outlets"][0]["eligibility"]["reasons"].insert(0, "sample")
    run["evidence_status"] = "sample"
    assert verify_public_snapshot(honest_snapshot).verified
    run["judgments"][0]["citations"] = [{"url": "https://example.org/report"}]
    assert not verify_public_snapshot(honest_snapshot).verified


def test_appeal_binds_to_run_and_preserves_ledger(honest_snapshot):
    from copy import deepcopy
    from open_accuracy_algorithm.appeals import validate

    before = deepcopy(honest_snapshot)
    appeal = dict(schema="appeal-v1", claim_id=1, run_id=10,
                  blinded_hash=before["claims"][0]["blinded_hash"],
                  original_verdict="VERIFIED_ACCURATE", source="https://example.org/data",
                  reason="The figure excludes the first quarter.")
    digest = validate(honest_snapshot, appeal)
    decision = dict(appeal_sha256=digest, outcome="correct", reviewers=["A", "B"],
                    resolved_on="2026-01-02", rationale="The original figure covers just nine months.")
    assert validate(honest_snapshot, appeal, decision) == digest
    for change in [dict(claim_id=True), dict(run_id=99), dict(original_verdict="UNVERIFIED"),
                   dict(blinded_hash="changed"), dict(source="http://example.org"),
                   dict(source="https://user:pwd@example.org"), dict(reason="No"), dict(votes=100)]:
        with pytest.raises(ValueError):
            validate(honest_snapshot, {**appeal, **change})
    for change in [dict(reviewers=["A", " a "]), dict(resolved_on="2025-12-31"),
                   dict(appeal_sha256="changed"), dict(outcome="popular")]:
        with pytest.raises(ValueError):
            validate(honest_snapshot, appeal, {**decision, **change})
    assert honest_snapshot == before
