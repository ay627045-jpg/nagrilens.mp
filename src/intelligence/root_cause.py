"""Explainer and root-cause taxonomy mapper for grievance clusters."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Sequence, Tuple


@dataclass(frozen=True)
class RootCauseClassification:
    """Mapped root-cause class with confidence score and human-readable reasoning."""

    root_cause_type: str
    confidence: float
    reasoning: str


_TEXT_CUES: Dict[str, Tuple[str, ...]] = {
    "closure_without_resolution": (
        "phone",
        "telephonic",
        "falsely",
        "without visit",
        "jhootha",
        "jhoota",
        "nirakaran",
        "फर्जी",
        "फोन",
        "बिना मौके",
    ),
    "resource_gap": (
        "lineman",
        "staff",
        "shortage",
        "vacant",
        "vacancy",
        "doctor",
        "anm",
        "stockout",
        "kami",
        "कमी",
        "लाइनमैन",
        "खाली",
    ),
    "process_failure": (
        "ekyc",
        "portal",
        "server",
        "error",
        "504",
        "sync",
        "biometric",
        "reject",
        "verification",
        "namantaran",
        "certificate",
        "पोर्टल",
        "एरर",
    ),
    "coordination_gap": (
        "noc",
        "coordination",
        "phed",
        "pwd",
        "both departments",
        "blame",
        "transferred",
        "तालमेल",
        "एक-दूसरे",
        "trench",
        "khodi",
    ),
    "infrastructure_fault": (
        "handpump",
        "cylinder",
        "pipe",
        "pipeline",
        "transformer",
        "culvert",
        "drain",
        "nali",
        "pothole",
        "broken",
        "collapse",
        "हैंडपंप",
        "ट्रांसफार्मर",
        "नाली",
        "पुलिया",
    ),
}


def classify_cluster_root_cause(
    top_terms: Sequence[str],
    sample_texts: Sequence[str],
    resolution_notes: Sequence[str],
    reopen_rate: float,
    repeat_rate: float,
    sla_breach_rate: float,
    closed_repeat_n_days_rate: float,
    median_close_days: float = 5.0,
) -> RootCauseClassification:
    """Map a grievance cluster to the 5-class root-cause taxonomy with explanation."""
    combined_text = " ".join(list(top_terms) + list(sample_texts)).lower()
    notes_text = " ".join(resolution_notes).lower()

    scores: Dict[str, float] = {
        "closure_without_resolution": 0.0,
        "resource_gap": 0.0,
        "process_failure": 0.0,
        "coordination_gap": 0.0,
        "infrastructure_fault": 0.10,  # small prior for physical service faults
    }

    # 1. Operational signals
    # Fast telephonic/paper closures followed by rapid reopens/repeats indicate closure without resolution
    if median_close_days <= 2.5 and (closed_repeat_n_days_rate >= 0.50 or reopen_rate >= 0.45):
        scores["closure_without_resolution"] += 0.50
    elif reopen_rate >= 0.55 and sla_breach_rate < 0.15:
        scores["closure_without_resolution"] += 0.30

    if sla_breach_rate >= 0.65:
        scores["resource_gap"] += 0.30
    elif sla_breach_rate >= 0.45:
        scores["resource_gap"] += 0.16
    if repeat_rate >= 0.55 and median_close_days > 2.5:
        scores["infrastructure_fault"] += 0.22

    # 2. Text & resolution-note cues
    for rc_type, cues in _TEXT_CUES.items():
        hits_text = sum(1 for c in cues if c in combined_text)
        hits_notes = sum(1 for c in cues if c in notes_text)
        scores[rc_type] += min(0.65, hits_text * 0.16 + hits_notes * 0.24)

    best_type = max(scores, key=lambda k: scores[k])
    sorted_vals = sorted(scores.values(), reverse=True)
    margin = sorted_vals[0] - (sorted_vals[1] if len(sorted_vals) > 1 else 0.0)
    confidence = round(min(0.96, max(0.52, 0.58 + margin * 0.75)), 3)

    reason_parts = [
        f"Mapped to '{best_type}' (score={scores[best_type]:.2f})",
        f"repeat_rate={repeat_rate:.0%}",
        f"reopen_rate={reopen_rate:.0%}",
        f"sla_breach={sla_breach_rate:.0%}",
        f"closed_repeat_14d={closed_repeat_n_days_rate:.0%}",
    ]
    if top_terms:
        reason_parts.append("top_terms=" + ", ".join(list(top_terms)[:4]))

    return RootCauseClassification(
        root_cause_type=best_type,
        confidence=confidence,
        reasoning="; ".join(reason_parts),
    )
