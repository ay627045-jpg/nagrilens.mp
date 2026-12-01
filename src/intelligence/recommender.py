"""Rule-based + retrieval-based preventive intervention recommender with shadow-mode labels."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.intelligence.clustering import DetectedCluster


@dataclass(frozen=True)
class PlaybookEntry:
    """Preventive service-delivery intervention template."""

    playbook_id: str
    root_cause_type: str
    department: str
    keywords: str
    action_text: str
    rationale: str


PREVENTIVE_PLAYBOOKS: Tuple[PlaybookEntry, ...] = (
    PlaybookEntry(
        playbook_id="PB-INFRA-PHED",
        root_cause_type="infrastructure_fault",
        department="PHED",
        keywords="handpump cylinder pipe borehole water supply broken repair",
        action_text=(
            "Dispatch PHED mobile maintenance unit for permanent cylinder/rising-pipe "
            "replacement and log physical asset condition check across neighbouring handpumps."
        ),
        rationale="Repeated complaints in the same ward/block indicate structural asset wear rather than isolated minor faults.",
    ),
    PlaybookEntry(
        playbook_id="PB-INFRA-URBAN",
        root_cause_type="infrastructure_fault",
        department="Urban Development",
        keywords="drain nali culvert collapsed sewage overflow waterlogging",
        action_text=(
            "Schedule municipal civil engineering inspection for culvert/drain structural repair "
            "instead of temporary desilting, and verify downstream drainage flow."
        ),
        rationale="Recurring sewage overflow after cleaning indicates structural blockage or collapsed culvert.",
    ),
    PlaybookEntry(
        playbook_id="PB-INFRA-GEN",
        root_cause_type="infrastructure_fault",
        department="*",
        keywords="transformer pole road pothole pipeline structural asset damage",
        action_text=(
            "Initiate preventive asset overhaul / spare-part replacement drive for the affected "
            "block cluster and verify restoration with post-repair field sign-off."
        ),
        rationale="High repeat density around a single physical asset class points to deferred structural maintenance.",
    ),
    PlaybookEntry(
        playbook_id="PB-FAKE-CLOSURE",
        root_cause_type="closure_without_resolution",
        department="*",
        keywords="phone telephonic closed without visit reopen repeat fake verification",
        action_text=(
            "Enable mandatory field-visit verification (geo-tagged work log / citizen callback confirmation) "
            "before closing tickets in this block, and queue repeat-within-14-days tickets for physical re-inspection."
        ),
        rationale="Rapid closures followed by immediate reopens/repeats indicate workflow closure without ground resolution.",
    ),
    PlaybookEntry(
        playbook_id="PB-RESOURCE-GAP",
        root_cause_type="resource_gap",
        department="*",
        keywords="lineman staff vacant shortage doctor anm stockout sla breach",
        action_text=(
            "Arrange temporary mobile team / adjacent-block technician roster coverage to clear "
            "SLA-breached backlog, and route staffing/supply requisition note to District Administration."
        ),
        rationale="Elevated SLA breaches paired with staffing/stock keywords point to local capacity shortfall.",
    ),
    PlaybookEntry(
        playbook_id="PB-PROCESS-FAIL",
        root_cause_type="process_failure",
        department="*",
        keywords="ekyc portal server error 504 biometric sync certificate namantaran reject",
        action_text=(
            "Coordinate district IT/NIC team to resolve portal/eKYC sync error and organize a "
            "block-level facilitation camp with offline fallback verification for affected citizens."
        ),
        rationale="Clustered portal/verification failures create systemic rejections across eligible citizens.",
    ),
    PlaybookEntry(
        playbook_id="PB-COORD-GAP",
        root_cause_type="coordination_gap",
        department="*",
        keywords="phed pwd noc coordination trench road cut pipeline transfer blame",
        action_text=(
            "Convene joint PHED–PWD–Municipal ward inspection to align excavation and road restoration "
            "timeline under a single 7-day joint completion checklist."
        ),
        rationale="Complaints bouncing between departments require unified inter-agency sign-off.",
    ),
)


@dataclass(frozen=True)
class RecommendedIntervention:
    """Preventive intervention suggestion requiring mandatory officer review."""

    intervention_id: str
    cluster_id: str
    alert_id: Optional[str]
    department: str
    district: str
    block_ward: str
    root_cause_type: str
    recommended_action: str
    explanation: str
    confidence_score: float
    human_review_required: bool
    source: str
    before_repeat_rate: float


def recommend_interventions(
    clusters: Sequence[DetectedCluster],
    alert_by_cluster: Optional[Dict[str, str]] = None,
) -> List[RecommendedIntervention]:
    """Generate rule + retrieval-based preventive recommendations for detected clusters."""
    if not clusters:
        return []

    alert_lookup = alert_by_cluster or {}
    pb_docs = [f"{pb.root_cause_type} {pb.department} {pb.keywords}" for pb in PREVENTIVE_PLAYBOOKS]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2))
    pb_matrix = vectorizer.fit_transform(pb_docs)

    recommendations: List[RecommendedIntervention] = []
    for seq, cl in enumerate(clusters, start=1):
        query_doc = " ".join(
            [cl.root_cause_type, cl.department, cl.category]
            + list(cl.top_terms)
            + list(cl.example_redacted_texts)
        )
        q_vec = vectorizer.transform([query_doc])
        sims = cosine_similarity(q_vec, pb_matrix).ravel()

        best_idx = 0
        best_score = -1.0
        for idx, pb in enumerate(PREVENTIVE_PLAYBOOKS):
            rule_bonus = 0.0
            if pb.root_cause_type == cl.root_cause_type:
                rule_bonus += 0.55
            if pb.department == cl.department:
                rule_bonus += 0.25
            elif pb.department == "*":
                rule_bonus += 0.10
            combined = rule_bonus + 0.35 * float(sims[idx])
            if combined > best_score:
                best_score = combined
                best_idx = idx

        chosen = PREVENTIVE_PLAYBOOKS[best_idx]
        conf = round(min(0.95, max(0.50, 0.50 * cl.root_cause_confidence + 0.45 * min(1.0, best_score))), 3)

        explanation = (
            f"Matched playbook {chosen.playbook_id} (rule+retrieval score={best_score:.2f}). "
            f"Cluster {cl.cluster_id} in {cl.block_ward}, {cl.district} ({cl.department}) shows "
            f"{cl.grievance_count} complaints with {cl.repeat_rate:.0%} repeat rate, "
            f"{cl.reopen_rate:.0%} reopen rate, and {cl.sla_breach_rate:.0%} SLA breach rate. "
            f"Key terms: {', '.join(cl.top_terms[:4]) or 'N/A'}. {chosen.rationale}"
        )

        recommendations.append(
            RecommendedIntervention(
                intervention_id=f"INT-{seq:05d}",
                cluster_id=cl.cluster_id,
                alert_id=alert_lookup.get(cl.cluster_id),
                department=cl.department,
                district=cl.district,
                block_ward=cl.block_ward,
                root_cause_type=cl.root_cause_type,
                recommended_action=chosen.action_text,
                explanation=explanation,
                confidence_score=conf,
                human_review_required=True,  # Strictly enforced guardrail
                source="rule+retrieval",
                before_repeat_rate=cl.repeat_rate,
            )
        )

    return recommendations
