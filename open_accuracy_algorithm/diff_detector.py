"""Snapshot hashing and stealth-edit vs. transparent-correction diffing."""

from __future__ import annotations

import difflib
import hashlib
import re
from dataclasses import dataclass

_CORRECTION_NOTICE_RE = re.compile(
    r"\b(correction:|editor['’]s note:|clarification:|retraction:|update:|an earlier version of this (?:article|story|report)\b)",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")


@dataclass(frozen=True)
class SnapshotDiffResult:
    content_hash: str
    changed: bool
    has_correction_notice: bool
    is_stealth_edit: bool
    diff_summary: str


def compute_content_hash(headline: str, body_text: str) -> str:
    payload = f"{headline.strip()}\n---\n{body_text.strip()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def analyze_snapshot_diff(
    prev_headline: str,
    prev_body: str,
    new_headline: str,
    new_body: str,
) -> SnapshotDiffResult:
    """
    Compare a newly crawled article snapshot against its prior archived snapshot.
    Distinguishes no-op changes, transparent corrections (with visible correction
    or editor's notice), and stealth edits (substantive factual/headline rewrites
    without any visible correction notice).
    """
    new_hash = compute_content_hash(new_headline, new_body)
    prev_hash = compute_content_hash(prev_headline, prev_body)
    has_notice = bool(_CORRECTION_NOTICE_RE.search(new_body))

    if new_hash == prev_hash:
        return SnapshotDiffResult(
            content_hash=new_hash,
            changed=False,
            has_correction_notice=has_notice,
            is_stealth_edit=False,
            diff_summary="No changes detected since prior snapshot.",
        )

    headline_changed = prev_headline.strip() != new_headline.strip()
    prev_nums = _NUMBER_RE.findall(f"{prev_headline} {prev_body}")
    new_nums = _NUMBER_RE.findall(f"{new_headline} {new_body}")
    numbers_changed = prev_nums != new_nums

    prev_lines = [line.strip() for line in prev_body.splitlines() if line.strip()]
    new_lines = [line.strip() for line in new_body.splitlines() if line.strip()]
    diff_lines = list(
        difflib.unified_diff(
            prev_lines,
            new_lines,
            fromfile="previous_snapshot",
            tofile="new_snapshot",
            lineterm="",
            n=1,
        )
    )

    added_count = sum(1 for l in diff_lines if l.startswith("+") and not l.startswith("+++"))
    removed_count = sum(1 for l in diff_lines if l.startswith("-") and not l.startswith("---"))

    substantive_change = headline_changed or numbers_changed or (added_count + removed_count) >= 2
    is_stealth = substantive_change and not has_notice

    summary_parts: list[str] = []
    if headline_changed:
        summary_parts.append(f'Headline altered: "{prev_headline}" -> "{new_headline}"')
    if numbers_changed:
        summary_parts.append("Quantitative figures modified in text.")
    if added_count or removed_count:
        summary_parts.append(f"{removed_count} block(s) removed, {added_count} block(s) added.")
    if has_notice:
        summary_parts.append("Transparent correction/editor's note present.")
    elif is_stealth:
        summary_parts.append("STEALTH EDIT FLAGGED: Material changes made without visible correction notice.")

    return SnapshotDiffResult(
        content_hash=new_hash,
        changed=True,
        has_correction_notice=has_notice,
        is_stealth_edit=is_stealth,
        diff_summary=" ".join(summary_parts),
    )
