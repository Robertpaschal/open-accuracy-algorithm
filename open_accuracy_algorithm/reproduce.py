"""Check the internal consistency of exported ledger data and rankings."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from open_accuracy_algorithm.primary import compare_claim
from open_accuracy_algorithm.ranking import eligibility, rank_cards
from open_accuracy_algorithm.blinder import blind_claim_text
from open_accuracy_algorithm.consensus import ModelVote, VALID_VERDICTS, aggregate_votes
from open_accuracy_algorithm.evidence import evidence_status, is_reference_url
from open_accuracy_algorithm.diff_detector import compute_content_hash
from open_accuracy_algorithm.scoring import (
    ArticleScoreInput,
    ClaimScoreInput,
    compute_accuracy_score,
    compute_composite_index,
    compute_correction_integrity,
    compute_headline_fidelity,
)


@dataclass
class ReproducibilityDiscrepancy:
    scope: str
    entity: str
    field: str
    published_value: Any
    recomputed_value: Any


@dataclass
class ReproducibilityReport:
    algorithm_version: str
    snapshot_sha256: str
    outlets_checked: int = 0
    journalists_checked: int = 0
    claims_checked: int = 0
    source_comparisons: int = 0
    source_conflicts: int = 0
    runs_checked: int = 0
    blinding_hashes_valid: int = 0
    consensus_runs_valid: int = 0
    outlet_scores_matched: int = 0
    journalist_scores_matched: int = 0
    article_versions_checked: int = 0
    article_hashes_valid: int = 0
    discrepancies: list[ReproducibilityDiscrepancy] = field(default_factory=list)

    @property
    def verified(self) -> bool:
        return not self.discrepancies and self.claims_checked > 0

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "verified": self.verified}

    def check(self, scope, entity, key, actual, expected):
        if actual == expected and isinstance(actual, bool) == isinstance(expected, bool):
            return True
        self.discrepancies.append(ReproducibilityDiscrepancy(scope, entity, key, actual, expected))
        return False


def _rows(record, key, *, optional=False):
    rows = record[key]
    if not isinstance(rows, list) or (not rows and not optional):
        raise ValueError(f"{key} must be a {'possibly empty' if optional else 'nonempty'} list")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or type(row["id"]) is not int or row["id"] in ids:
            raise ValueError(f"Invalid or duplicate ID in {key}")
        ids.add(row["id"])
    return rows


def _check_runs(report, claim, outlet, author, is_demo):
    entity = f"claim:{claim['id']}"
    text = claim["blinded_text"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"Missing blinded text for {entity}")
    blinded = blind_claim_text(claim["original_text"], outlet["name"], outlet["domain"], author)
    report.check("claim_blinding", entity, "blinded_text", text, blinded.blinded_text)
    report.check("claim_blinding", entity, "leak_check_passed", blinded.leak_check_passed, True)
    digest = hashlib.sha256(text.encode()).hexdigest()
    report.blinding_hashes_valid += report.check("claim_blinding", entity, "blinded_hash", claim["blinded_hash"], digest)
    runs = _rows(claim, "verification_runs")
    latest = max(runs, key=lambda r: (datetime.fromisoformat(r["executed_at"]), r["id"]))
    opinion = claim["claim_type"] == "OPINION"
    for run in runs:
        label = f"run:{run['id']}"
        def check(key, expected):
            report.check("consensus_run", label, key, run.get(key), expected)

        check("blinded_input_hash", digest)
        check("blinded_input_text", text)
        check("leak_check_passed", True)
        judgments = _rows(run, "judgments", optional=True)
        if type(is_demo) is not bool:
            raise ValueError("Article is_demo must be a boolean")
        if opinion:
            check("evidence", [])
            check("evidence_status", "opinion")
            check("judgments", [])
            verdict, agreement = "UNVERIFIED", 1.0
        else:
            report.runs_checked += 1
            before = len(report.discrepancies)
            votes = []
            models = set()
            for j in judgments:
                model = (j["provider_name"], j["model_name"])
                if not all(isinstance(v, str) and v.strip() for v in model) or model in models:
                    raise ValueError(f"Invalid or repeated model in {label}")
                models.add(model)
                if j["verdict"] not in VALID_VERDICTS:
                    raise ValueError(f"Invalid vote in {label}")
                citations = j["citations"]
                if not isinstance(citations, list) or any(not is_reference_url(c["url"]) for c in citations):
                    raise ValueError(f"Invalid citation in {label}")
                votes.append(ModelVote(*model, j["verdict"], j["confidence"], j["reasoning"], citations))
            if not votes:
                report.check("consensus_run", label, "judgments", 0, "at least one vote")
            result = aggregate_votes(votes)
            status = evidence_status(claim["claim_type"], is_demo,
                                     (v.provider_name for v in votes), bool(result.citations))
            check("evidence_status", status)
            if status in {"sample", "heuristic"}:
                check("evidence", [])
                if result.citations:
                    report.check("consensus_run", label, "citations", result.citations, [])
            else:
                check("evidence", result.citations)
            verdict, agreement = result.aggregate_verdict, result.consensus_agreement
        check("aggregate_verdict", verdict)
        check("consensus_agreement", agreement)
        if not opinion and len(report.discrepancies) == before:
            report.consensus_runs_valid += 1
        if run is latest:
            report.check("claim", entity, "current_verdict", claim["current_verdict"], verdict)
            report.check("claim", entity, "consensus_agreement", claim["consensus_agreement"], agreement)
            report.check("claim", entity, "latest_horizon", claim["latest_horizon"], run["horizon"])


def _check_cards(report, kind, cards, articles, claims):
    grouped_articles = defaultdict(list)
    grouped_claims = defaultdict(list)
    ids = {card["id"]: card["slug"] for card in cards}
    if len(set(ids.values())) != len(cards):
        raise ValueError(f"Duplicate {kind} slug")
    for rows, groups in ((articles, grouped_articles), (claims, grouped_claims)):
        for row in rows:
            key = row[kind + "_id"]
            if key is None and kind == "journalist":
                continue
            if type(key) is not int or key not in ids:
                raise ValueError(f"Unknown {kind} ID on record {row['id']}")
            if kind == "outlet" or "article_id" in row:
                report.check("attribution", f"{kind}:{key}", "slug", row[kind + "_slug"], ids[key])
            groups[key].append(row)

    ranking = []
    originals = {card["id"]: card for card in cards}
    for card in cards:
        key = card["id"]
        arts = [ArticleScoreInput(a["headline_fidelity_score"], a["correction_status"])
                for a in grouped_articles[key]]
        inputs = [ClaimScoreInput(c["claim_type"], c["current_verdict"], c["correction_issued"])
                  for c in grouped_claims[key]]
        acc, resolved, counts = compute_accuracy_score(inputs)
        corr, stealth, corrections = compute_correction_integrity(arts, inputs)
        fid = compute_headline_fidelity(arts)
        comp = compute_composite_index(acc, corr, fid, resolved)
        expected = dict(accuracy_score=acc, correction_integrity=corr, headline_fidelity=fid,
                        composite_index=comp, resolved_claims=resolved, total_claims=sum(counts.values()),
                        total_articles=len(arts), verdict_counts=counts, stealth_edits=stealth,
                        transparent_corrections=corrections)
        expected["eligibility"] = eligibility(
            card["is_demo"] or any(a["is_demo"] for a in grouped_articles[key]),
            ((c["article_id"], c["original_text"], c["claim_type"], c["current_verdict"])
             for c in grouped_claims[key]),
        )
        ranking.append(dict(expected, name=card["name"], id=key))

    matched = 0
    for expected in rank_cards(ranking):
        card = originals[expected["id"]]
        before = len(report.discrepancies)
        for name, value in expected.items():
            report.check(kind + "_score", card["slug"], name, card[name], value)
        matched += len(report.discrepancies) == before
    return matched


def _audit(report, snapshot):
    report.check("snapshot", "ledger", "algorithm_version", snapshot.get("algorithm_version"), report.algorithm_version)
    outlets = _rows(snapshot, "outlets")
    journalists = _rows(snapshot, "journalists", optional=True)
    articles = _rows(snapshot, "articles")
    claims = _rows(snapshot, "claims")
    sources = {o["id"]: o for o in outlets}
    authors = {j["id"]: j["name"] for j in journalists}
    by_id = {a["id"]: a for a in articles}
    counts = Counter(c["article_id"] for c in claims)
    for article in articles:
        label = f"article:{article['id']}"
        report.check("article", label, "claims_count", article["claims_count"], counts[article["id"]])
        score = article["headline_fidelity_score"]
        if type(score) not in (int, float) or not 0 <= score <= 100:
            raise ValueError(f"Invalid fidelity for {label}")
        if article["correction_status"] not in {"NONE", "STEALTH_EDIT", "TRANSPARENT_CORRECTION", "UNCORRECTED_ERROR"}:
            raise ValueError(f"Invalid correction status for {label}")
        for version in _rows(article, "snapshots"):
            report.article_versions_checked += 1
            digest = compute_content_hash(version["headline"], version["body_text"])
            report.article_hashes_valid += report.check("article", f"version:{version['id']}", "content_hash",
                                                        version["content_hash"], digest)
    for claim in claims:
        if claim["claim_type"] not in {"FACTUAL_CLAIM", "PREDICTION", "OPINION"} or type(claim["correction_issued"]) is not bool:
            raise ValueError(f"Invalid scoring inputs for claim {claim['id']}")
        article = by_id[claim["article_id"]]
        for key in ("outlet_id", "journalist_id"):
            report.check("attribution", f"claim:{claim['id']}", key, claim[key], article[key])
        expected = compare_claim(claim["original_text"], claim["claim_type"])
        if expected is not None:
            report.source_comparisons += 1
            report.source_conflicts += expected["result"] == "conflicts"
        report.check("primary_source", f"claim:{claim['id']}", "source_comparison",
                     claim.get("source_comparison"), expected)
        report.claims_checked += 1
        _check_runs(report, claim, sources[claim["outlet_id"]], authors.get(claim["journalist_id"]), article["is_demo"])
    report.outlets_checked = len(outlets)
    report.outlet_scores_matched = _check_cards(report, "outlet", outlets, articles, claims)
    report.journalists_checked = len(journalists)
    report.journalist_scores_matched = _check_cards(report, "journalist", journalists, articles, claims)


def verify_public_snapshot(snapshot: dict[str, Any], algorithm_version: str = "1.2.0") -> ReproducibilityReport:
    """Reproduce the ledger using the installed algorithm, excluding export time from the digest."""
    from open_accuracy_algorithm import ALGORITHM_VERSION

    report = ReproducibilityReport(ALGORITHM_VERSION, "")
    try:
        if not isinstance(snapshot, dict):
            raise ValueError("Expected a snapshot object")
        content = {k: v for k, v in snapshot.items() if k != "exported_at"}
        canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), allow_nan=False)
        report.snapshot_sha256 = hashlib.sha256(canonical.encode()).hexdigest()
        report.check("snapshot", "ledger", "requested_version", algorithm_version, ALGORITHM_VERSION)
        _audit(report, snapshot)
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        report.check("snapshot", "ledger", "schema", f"{type(exc).__name__}: {exc}", "valid public snapshot")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Independently verify published Open Accuracy Ledger scores against a public JSON snapshot."
    )
    parser.add_argument("snapshot_file", help="Path to public snapshot JSON exported from /api/v1/public-snapshot")
    args = parser.parse_args()

    path = Path(args.snapshot_file)
    if not path.exists():
        print(f"Error: snapshot file not found: {path}", file=sys.stderr)
        sys.exit(2)

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    report = verify_public_snapshot(data)
    print(json.dumps(report.to_dict(), indent=2))
    sys.exit(0 if report.verified else 1)


if __name__ == "__main__":
    main()
