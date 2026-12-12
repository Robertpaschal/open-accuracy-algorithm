"""
Open Accuracy Algorithm — Standalone, zero-dependency open-source scoring &
verification specification for the Open Accuracy Ledger.
"""

from open_accuracy_algorithm.blinder import BlindingResult, blind_claim_text
from open_accuracy_algorithm.consensus import (
    CONSENSUS_QUORUM_THRESHOLD,
    ConsensusResult,
    ModelVote,
    VALID_VERDICTS,
    aggregate_votes,
)
from open_accuracy_algorithm.diff_detector import (
    SnapshotDiffResult,
    analyze_snapshot_diff,
    compute_content_hash,
)
from open_accuracy_algorithm.fidelity import score_headline_fidelity_deterministic
from open_accuracy_algorithm.prompts import (
    EXTRACTION_SYSTEM_PROMPT,
    HORIZON_ORDER,
    PROMPT_VERSION,
    VERIFICATION_SYSTEM_PROMPT,
)
from open_accuracy_algorithm.reproduce import ReproducibilityReport, verify_public_snapshot
from open_accuracy_algorithm.scoring import (
    COMPOSITE_WEIGHTS,
    CORRECTION_PENALTIES,
    RESOLVED_VERDICTS,
    VERDICT_WEIGHTS,
    ArticleScoreInput,
    ClaimScoreInput,
    compute_accuracy_score,
    compute_composite_index,
    compute_correction_integrity,
    compute_headline_fidelity,
)

ALGORITHM_VERSION = "1.2.0"

__all__ = [
    "ALGORITHM_VERSION",
    "PROMPT_VERSION",
    "HORIZON_ORDER",
    "EXTRACTION_SYSTEM_PROMPT",
    "VERIFICATION_SYSTEM_PROMPT",
    "VALID_VERDICTS",
    "CONSENSUS_QUORUM_THRESHOLD",
    "VERDICT_WEIGHTS",
    "RESOLVED_VERDICTS",
    "COMPOSITE_WEIGHTS",
    "CORRECTION_PENALTIES",
    "BlindingResult",
    "blind_claim_text",
    "ModelVote",
    "ConsensusResult",
    "aggregate_votes",
    "SnapshotDiffResult",
    "compute_content_hash",
    "analyze_snapshot_diff",
    "score_headline_fidelity_deterministic",
    "ArticleScoreInput",
    "ClaimScoreInput",
    "compute_accuracy_score",
    "compute_correction_integrity",
    "compute_headline_fidelity",
    "compute_composite_index",
    "ReproducibilityReport",
    "verify_public_snapshot",
]
