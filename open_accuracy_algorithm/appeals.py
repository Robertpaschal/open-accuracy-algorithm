"""Offline review of community evidence. No URL retrieval or ledger mutation."""
import argparse
import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path

from .evidence import is_reference_url
from .reproduce import verify_public_snapshot


def require(condition, message):
    if not condition:
        raise ValueError(message)


def note(value):
    return isinstance(value, str) and 20 <= len(value.strip()) <= 1000


def validate(snapshot, proposal, decision=None):
    require(verify_public_snapshot(snapshot).verified, "Snapshot failed reproduction")
    require(isinstance(proposal, dict) and set(proposal) == {
        "schema", "claim_id", "run_id", "blinded_hash", "original_verdict", "source", "reason"
    } and proposal["schema"] == "appeal-v1", "Unexpected appeal fields or version")
    require(all(type(proposal[k]) is int for k in ("claim_id", "run_id")), "Invalid IDs")
    claim = next((c for c in snapshot["claims"] if c["id"] == proposal["claim_id"]), None)
    require(claim and claim["blinded_hash"] == proposal["blinded_hash"], "Claim mismatch")
    run = next((r for r in claim["verification_runs"] if r["id"] == proposal["run_id"]), None)
    require(run and run["aggregate_verdict"] == proposal["original_verdict"], "Run mismatch")
    url = proposal["source"]
    require(is_reference_url(url) and url.startswith("https://") and len(url) <= 2048
            and "\\" not in url, "Public HTTPS evidence required")
    require(note(proposal["reason"]), "Explain the discrepancy in 20–1000 characters")
    digest = hashlib.sha256(json.dumps(proposal, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if decision is not None:
        require(isinstance(decision, dict) and set(decision) == {
            "appeal_sha256", "outcome", "reviewers", "resolved_on", "rationale"
        } and decision["appeal_sha256"] == digest, "Decision must reference this exact appeal")
        require(decision["outcome"] in ("upheld", "correct", "inconclusive")
                and note(decision["rationale"]), "Missing outcome or rationale")
        reviewers = decision["reviewers"]
        require(isinstance(reviewers, list) and len(reviewers) == 2
                and all(isinstance(r, str) and r.strip() for r in reviewers)
                and len({r.strip().casefold() for r in reviewers}) == 2, "Two distinct reviewers required")
        resolved = date.fromisoformat(decision["resolved_on"])
        require(datetime.fromisoformat(run["executed_at"]).date() <= resolved <= datetime.now(timezone.utc).date(),
                "Invalid resolution date")
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("appeal", type=Path)
    parser.add_argument("--decision", type=Path)
    args = parser.parse_args()
    try:
        decision = json.loads(args.decision.read_text(encoding="utf-8")) if args.decision else None
        require(not args.decision or isinstance(decision, dict), "Invalid decision")
        digest = validate(json.loads(args.snapshot.read_text(encoding="utf-8")),
                          json.loads(args.appeal.read_text(encoding="utf-8")), decision)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
    print(json.dumps({"appeal_sha256": digest, "decision_checked": decision is not None}))


if __name__ == "__main__":
    main()
