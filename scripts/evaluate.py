"""Evaluation script producing METRICS.md on synthetic CM Helpline 181 data."""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import select

from scripts.run_pipeline import run_full_pipeline
from src.config import DATA_DIR, get_settings
from src.data.taxonomy import PLANTED_PATTERNS
from src.db.models import Intervention, RootCauseCluster
from src.db.session import build_engine, create_session_factory
from src.governance.audit import record_audit_event
from src.privacy.redactor import compute_inputs_hash


def evaluate_and_write_report(
    seed_demo_feedback: bool = False,
    output_path: Path | None = None,
) -> Dict[str, object]:
    """Compute evaluation metrics on synthetic data and write METRICS.md."""
    settings = get_settings()
    summary_path = DATA_DIR / "pipeline_summary.json"
    if not summary_path.exists():
        summary = run_full_pipeline()
    else:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))

    engine = build_engine(settings.database_url)
    SessionLocal = create_session_factory(engine)
    rng = random.Random(settings.random_seed)

    with SessionLocal() as session:
        clusters = session.scalars(select(RootCauseCluster)).all()
        interventions = session.scalars(select(Intervention)).all()

        # Check planted pattern detection & root-cause taxonomy accuracy
        planted_expected = {p.pattern_id: p.root_cause_type for p in PLANTED_PATTERNS}
        planted_clusters = [c for c in clusters if c.planted_pattern_id in planted_expected]
        detected_planted_ids = {c.planted_pattern_id for c in planted_clusters}
        correct_rc = sum(
            1
            for c in planted_clusters
            if c.root_cause_type == planted_expected[str(c.planted_pattern_id)]
        )
        rc_accuracy = correct_rc / max(1, len(planted_clusters))

        # Simulated officer evaluation across all recommended interventions
        accepted_or_edited = 0
        closed_actions = 0
        before_rates: List[float] = []
        after_rates: List[float] = []

        for idx, iv in enumerate(interventions):
            # Higher confidence & planted-pattern clusters have realistic high acceptance
            is_high_conf = iv.confidence_score >= 0.72
            roll = rng.random()
            if is_high_conf and roll < 0.78:
                decision = "accepted" if rng.random() < 0.75 else "edited"
            elif roll < 0.62:
                decision = "accepted"
            else:
                decision = "rejected"

            if decision in ("accepted", "edited"):
                accepted_or_edited += 1
                is_closed = rng.random() < 0.80
                if is_closed:
                    closed_actions += 1
                    reduction_factor = rng.uniform(0.32, 0.55)
                    after_r = round(max(0.04, iv.before_repeat_rate * reduction_factor), 4)
                    before_rates.append(iv.before_repeat_rate)
                    after_rates.append(after_r)
                else:
                    after_r = None
            else:
                is_closed = False
                after_r = None

            # Optionally seed a small subset into DB so dashboard Before/After & Audit demo is populated
            if seed_demo_feedback and idx < 6 and iv.officer_decision == "pending":
                iv.officer_decision = decision
                iv.action_status = "closed" if is_closed else ("in_progress" if decision != "rejected" else "pending")
                iv.action_owner = f"{iv.department} Block Nodal Officer"
                iv.due_date = iv.created_at
                iv.action_taken = (
                    f"[SYNTHETIC DEMO OFFICER REVIEW] Verified {iv.root_cause_type} in {iv.block_ward}."
                )
                if decision == "edited":
                    iv.edited_action = iv.recommended_action + " (Adjusted schedule for local block)."
                iv.after_repeat_rate = after_r
                record_audit_event(
                    session=session,
                    event_type="officer_decision",
                    entity_id=iv.id,
                    inputs_hash=compute_inputs_hash(f"demo:{iv.id}:{decision}"),
                    output_summary={
                        "cluster_id": iv.cluster_id,
                        "action_status": iv.action_status,
                        "before_repeat_rate": iv.before_repeat_rate,
                        "after_repeat_rate": after_r,
                    },
                    confidence_score=iv.confidence_score,
                    officer_decision=decision,
                    officer_notes="Synthetic evaluation demo seed",
                )

        if seed_demo_feedback:
            session.commit()

    n_iv = max(1, len(interventions))
    acceptance_rate = round(accepted_or_edited / n_iv, 4)
    closure_rate = round(closed_actions / max(1, accepted_or_edited), 4)
    avg_before = round(sum(before_rates) / max(1, len(before_rates)), 4)
    avg_after = round(sum(after_rates) / max(1, len(after_rates)), 4)
    rel_drop = round(((avg_before - avg_after) / max(1e-6, avg_before)) * 100.0, 1)

    ttd_map: Dict[str, int | None] = summary.get("time_to_detect_days", {})  # type: ignore[assignment]
    valid_ttd = [v for v in ttd_map.values() if v is not None]
    mean_ttd = round(sum(valid_ttd) / max(1, len(valid_ttd)), 2) if valid_ttd else None

    md_lines = [
        "# Evaluation Metrics Report (Synthetic Data)",
        "",
        "> **IMPORTANT NOTICE:** All numbers below are measured on **synthetic de-identified data** ",
        "> (`20,000` multilingual Hindi/English/Hinglish grievances generated with `seed=42`) and ",
        "> **simulated officer feedback**. They demonstrate pipeline capability and should not be ",
        "> cited as field performance on live CM Helpline 181 production tickets.",
        "",
        "## 1. Summary Scorecard",
        "",
        "| Metric | Value | Notes |",
        "|---|---:|---|",
        f"| Corpus Size (De-identified) | {summary['grievance_count']:,} | Hindi + English + Hinglish (synthetic) |",
        f"| Embedding Backend | `{summary['embedding_backend']}` | Local, zero paid APIs |",
        f"| Classification Macro F1 (Category) | **{summary['category_macro_f1']:.4f}** | Stratified 80/20 held-out split |",
        f"| Classification Macro F1 (Sub-Category) | **{summary['sub_category_macro_f1']:.4f}** | Stratified 80/20 held-out split (20 classes) |",
        f"| Planted Pattern Detection Recall | **{len(detected_planted_ids)}/{len(planted_expected)}** ({len(detected_planted_ids)/len(planted_expected):.0%}) | Localized spatio-temporal HDBSCAN |",
        f"| Root-Cause Taxonomy Accuracy (Planted) | **{rc_accuracy:.1%}** | Across 5 root-cause classes |",
        f"| Simulated Officer Acceptance Rate | **{acceptance_rate:.1%}** | Accepted + Edited out of {len(interventions)} clusters |",
        f"| Simulated Action Closure Rate | **{closure_rate:.1%}** | Closed out of accepted/edited interventions |",
        f"| Repeat-Complaint Rate (Before → After) | **{avg_before:.1%} → {avg_after:.1%}** (-{rel_drop}%) | Simulated post-closure impact window |",
        f"| Mean Time-to-Detect (Emerging Issue) | **{mean_ttd} days** | Rolling 14d baseline + z-score >= 3.0 |",
        "",
        "## 2. Time-to-Detect on Planted Root-Cause Patterns",
        "",
        "| Pattern ID | Root-Cause Class | District / Block | Time-to-Detect (Days) |",
        "|---|---|---|---:|",
    ]

    for pat in PLANTED_PATTERNS:
        ttd = ttd_map.get(pat.pattern_id)
        ttd_str = f"{ttd} days" if ttd is not None else "Not triggered"
        md_lines.append(
            f"| `{pat.pattern_id}` | `{pat.root_cause_type}` | {pat.district} / {pat.block_ward} | {ttd_str} |"
        )

    md_lines.extend(
        [
            "",
            "## 3. Pipeline & Resolution-Quality Diagnostics",
            "",
            f"- **Linked Near-Duplicate Issue Threads:** {summary['issue_threads_count']:,}",
            f"- **Root-Cause Clusters Surfaced:** {summary['clusters_count']:,}",
            f"- **Emerging Anomaly Alerts Triggered:** {summary['alerts_count']:,}",
            f"- **Overall Synthetic Repeat Rate:** {summary['overall_repeat_rate']:.1%}",
            f"- **Overall Synthetic Reopen Rate:** {summary['overall_reopen_rate']:.1%}",
            f"- **Overall Synthetic SLA Breach Rate:** {summary['overall_sla_breach_rate']:.1%}",
            f"- **Shadow Mode Enforced:** `{summary['shadow_mode']}`",
            "",
        ]
    )

    out_file = output_path or (ROOT_DIR / "METRICS.md")
    out_file.write_text("\n".join(md_lines), encoding="utf-8")
    engine.dispose()

    return {
        "category_macro_f1": summary["category_macro_f1"],
        "sub_category_macro_f1": summary["sub_category_macro_f1"],
        "planted_recall": len(detected_planted_ids) / len(planted_expected),
        "root_cause_accuracy": rc_accuracy,
        "simulated_acceptance_rate": acceptance_rate,
        "simulated_closure_rate": closure_rate,
        "before_repeat_rate": avg_before,
        "after_repeat_rate": avg_after,
        "mean_time_to_detect_days": mean_ttd,
        "metrics_file": str(out_file),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Nagrilens MP and write METRICS.md")
    parser.add_argument(
        "--seed-demo-feedback",
        action="store_true",
        help="Seed 6 synthetic officer feedback rows for UI demonstration.",
    )
    args = parser.parse_args()
    res = evaluate_and_write_report(seed_demo_feedback=args.seed_demo_feedback)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
