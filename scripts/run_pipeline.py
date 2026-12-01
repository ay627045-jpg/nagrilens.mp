"""End-to-end batch intelligence pipeline for Nagrilens MP (shadow mode)."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import DATA_DIR, get_settings
from src.data.synthetic_generator import (
    BASE_START_DATE,
    generate_synthetic_grievances,
    persist_grievances,
)
from src.db.models import (
    AuditLog,
    EmergingAlert,
    Grievance,
    Intervention,
    IssueThread,
    RootCauseCluster,
)
from src.db.session import build_engine, create_session_factory, init_db
from src.governance.audit import record_audit_event
from src.governance.guardrails import (
    assert_no_individual_pii_exposure,
    assert_recommendation_guardrails,
    enforce_shadow_mode,
)
from src.intelligence.alerts import (
    AlertInputItem,
    compute_time_to_detect_on_planted,
    detect_emerging_alerts,
)
from src.intelligence.clustering import ClusterInputItem, build_root_cause_clusters
from src.intelligence.duplicates import ThreadInputItem, link_duplicate_threads
from src.intelligence.recommender import recommend_interventions
from src.intelligence.resolution_quality import QualityInputItem, compute_resolution_quality
from src.nlp.classifier import TaxonomyClassifier
from src.nlp.embeddings import MultilingualEmbedder
from src.nlp.preprocess import preprocess_text
from src.privacy.redactor import compute_inputs_hash


logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("nagrilens.pipeline")


def run_full_pipeline(
    total_count: int | None = None,
    use_fast_embeddings: bool = True,
    database_url: str | None = None,
    write_summary: bool = True,
) -> Dict[str, object]:
    """Execute the full synthetic generation + intelligence pipeline in strict shadow mode."""
    settings = get_settings()
    enforce_shadow_mode(settings)
    n_records = total_count or settings.synthetic_grievance_count

    engine = build_engine(database_url or settings.database_url)
    init_db(engine)
    SessionLocal = create_session_factory(engine)

    # Clear existing tables for idempotent demo/pipeline re-runs
    with SessionLocal() as session:
        for model in (AuditLog, Intervention, EmergingAlert, Grievance, RootCauseCluster, IssueThread):
            session.query(model).delete()
        session.commit()

    logger.info("1/7 Generating %d synthetic multilingual grievances with PII redaction...", n_records)
    records = generate_synthetic_grievances(total_count=n_records, seed=settings.random_seed)

    logger.info("2/7 Running Hindi/English/Hinglish normalization & embeddings...")
    pre_results = [preprocess_text(r.redacted_text) for r in records]
    norm_texts = [p.normalized_text for p in pre_results]
    langs = [p.language for p in pre_results]

    embedder = MultilingualEmbedder(use_fast_fallback=use_fast_embeddings)
    emb_res = embedder.encode(norm_texts, fit=True, use_cache=True)

    logger.info("3/7 Evaluating baseline taxonomy classifier (%s)...", emb_res.backend_name)
    classifier = TaxonomyClassifier(random_state=settings.random_seed)
    clf_metrics, pred_cats, pred_subs, pred_confs = classifier.evaluate_and_fit(
        norm_texts, emb_res.vectors, [r.sub_category for r in records]
    )

    logger.info("4/7 Linking near-duplicate complaints into issue threads...")
    thread_inputs = [
        ThreadInputItem(
            id=r.id,
            department=r.department,
            district=r.district,
            block_ward=r.block_ward,
            category=r.category,
            created_at=r.created_at,
            repeat_flag=r.repeat_flag,
            redacted_text=r.redacted_text,
        )
        for r in records
    ]
    threads, g_to_thread = link_duplicate_threads(
        thread_inputs,
        emb_res.vectors,
        similarity_threshold=settings.duplicate_similarity_threshold,
        time_window_days=settings.duplicate_time_window_days,
    )

    logger.info("5/7 Clustering root causes (HDBSCAN over service + location + time)...")
    cluster_inputs = [
        ClusterInputItem(
            id=r.id,
            department=r.department,
            district=r.district,
            block_ward=r.block_ward,
            category=r.category,
            sub_category=r.sub_category,
            created_at=r.created_at,
            closed_at=r.closed_at,
            status=r.status,
            reopen_flag=r.reopen_flag,
            repeat_flag=r.repeat_flag,
            redacted_text=r.redacted_text,
            normalized_text=norm_texts[i],
            resolution_note=r.resolution_note,
            planted_pattern_id=r.planted_pattern_id,
        )
        for i, r in enumerate(records)
    ]
    clusters, g_to_cluster = build_root_cause_clusters(
        cluster_inputs,
        emb_res.vectors,
        min_cluster_size=20 if n_records >= 5000 else 8,
        repeat_window_days=settings.repeat_window_days,
    )

    logger.info("6/7 Detecting emerging trends, quality signals, and recommendations...")
    alert_inputs = [
        AlertInputItem(
            id=r.id,
            department=r.department,
            district=r.district,
            block_ward=r.block_ward,
            created_at=r.created_at,
            cluster_id=g_to_cluster.get(r.id),
            planted_pattern_id=r.planted_pattern_id,
        )
        for r in records
    ]
    alerts = detect_emerging_alerts(alert_inputs)
    ttd_map = compute_time_to_detect_on_planted(alerts, BASE_START_DATE)

    alert_by_cluster: Dict[str, str] = {}
    for al in alerts:
        if al.cluster_id and al.cluster_id not in alert_by_cluster:
            alert_by_cluster[al.cluster_id] = al.alert_id

    recommendations = recommend_interventions(clusters, alert_by_cluster=alert_by_cluster)

    quality_inputs = [
        QualityInputItem(
            id=r.id,
            department=r.department,
            district=r.district,
            block_ward=r.block_ward,
            sub_category=r.sub_category,
            created_at=r.created_at,
            closed_at=r.closed_at,
            status=r.status,
            reopen_flag=r.reopen_flag,
            repeat_flag=r.repeat_flag,
        )
        for r in records
    ]
    quality_summary = compute_resolution_quality(
        quality_inputs, repeat_window_days=settings.repeat_window_days
    )

    logger.info("7/7 Persisting de-identified artifacts & shadow-mode audit logs to DB...")
    with SessionLocal() as session:
        session.bulk_insert_mappings(
            IssueThread,
            [
                {
                    "id": th.thread_id,
                    "department": th.department,
                    "district": th.district,
                    "block_ward": th.block_ward,
                    "category": th.category,
                    "representative_text": th.representative_text,
                    "grievance_count": th.grievance_count,
                    "repeat_count": th.repeat_count,
                    "first_seen_at": th.first_seen_at,
                    "last_seen_at": th.last_seen_at,
                }
                for th in threads
            ],
        )

        session.bulk_insert_mappings(
            RootCauseCluster,
            [
                {
                    "id": cl.cluster_id,
                    "department": cl.department,
                    "district": cl.district,
                    "block_ward": cl.block_ward,
                    "category": cl.category,
                    "root_cause_type": cl.root_cause_type,
                    "root_cause_confidence": cl.root_cause_confidence,
                    "root_cause_reasoning": cl.root_cause_reasoning,
                    "top_terms": list(cl.top_terms),
                    "example_redacted_texts": list(cl.example_redacted_texts),
                    "grievance_count": cl.grievance_count,
                    "repeat_rate": cl.repeat_rate,
                    "reopen_rate": cl.reopen_rate,
                    "sla_breach_rate": cl.sla_breach_rate,
                    "closed_repeat_n_days_rate": cl.closed_repeat_n_days_rate,
                    "trend_slope": cl.trend_slope,
                    "window_start": cl.window_start,
                    "window_end": cl.window_end,
                    "planted_pattern_id": cl.planted_pattern_id,
                }
                for cl in clusters
            ],
        )

        # Persist grievances with normalized_text, predicted taxonomy, thread_id, cluster_id
        session.bulk_insert_mappings(
            Grievance,
            [
                {
                    "id": r.id,
                    "redacted_text": r.redacted_text,
                    "normalized_text": norm_texts[i],
                    "inputs_hash": r.inputs_hash,
                    "pii_redacted_counts": r.pii_redacted_counts,
                    "language": langs[i],
                    "category": r.category,
                    "sub_category": r.sub_category,
                    "predicted_category": pred_cats[i],
                    "predicted_sub_category": pred_subs[i],
                    "department": r.department,
                    "district": r.district,
                    "block_ward": r.block_ward,
                    "created_at": r.created_at,
                    "closed_at": r.closed_at,
                    "status": r.status,
                    "reopen_flag": r.reopen_flag,
                    "repeat_flag": r.repeat_flag,
                    "resolution_note": r.resolution_note,
                    "planted_pattern_id": r.planted_pattern_id,
                    "thread_id": g_to_thread.get(r.id),
                    "cluster_id": g_to_cluster.get(r.id),
                }
                for i, r in enumerate(records)
            ],
        )

        session.bulk_insert_mappings(
            EmergingAlert,
            [
                {
                    "id": al.alert_id,
                    "department": al.department,
                    "district": al.district,
                    "block_ward": al.block_ward,
                    "alert_date": al.alert_date,
                    "baseline_count": al.baseline_count,
                    "observed_count": al.observed_count,
                    "z_score": al.z_score,
                    "severity": al.severity,
                    "summary": al.summary,
                    "cluster_id": al.cluster_id,
                    "planted_pattern_id": al.planted_pattern_id,
                }
                for al in alerts
            ],
        )

        for rec in recommendations:
            payload = {
                "human_review_required": rec.human_review_required,
                "explanation": rec.explanation,
                "confidence_score": rec.confidence_score,
            }
            assert_recommendation_guardrails(payload)
            assert_no_individual_pii_exposure(rec.explanation)

        session.bulk_insert_mappings(
            Intervention,
            [
                {
                    "id": rec.intervention_id,
                    "cluster_id": rec.cluster_id,
                    "alert_id": rec.alert_id,
                    "department": rec.department,
                    "district": rec.district,
                    "block_ward": rec.block_ward,
                    "root_cause_type": rec.root_cause_type,
                    "recommended_action": rec.recommended_action,
                    "explanation": rec.explanation,
                    "confidence_score": rec.confidence_score,
                    "human_review_required": rec.human_review_required,
                    "source": rec.source,
                    "officer_decision": "pending",
                    "action_status": "pending",
                    "before_repeat_rate": rec.before_repeat_rate,
                }
                for rec in recommendations
            ],
        )

        # Record audit logs for batch model outputs
        record_audit_event(
            session=session,
            event_type="classification",
            entity_id="BATCH_CLASSIFIER",
            inputs_hash=compute_inputs_hash(f"{n_records}:{emb_res.backend_name}"),
            output_summary={
                "sub_category_macro_f1": clf_metrics.sub_category_macro_f1,
                "category_macro_f1": clf_metrics.category_macro_f1,
                "embedding_backend": emb_res.backend_name,
            },
            confidence_score=float(pred_confs.mean()),
        )
        for rec in recommendations:
            record_audit_event(
                session=session,
                event_type="recommendation",
                entity_id=rec.intervention_id,
                inputs_hash=compute_inputs_hash(f"{rec.cluster_id}:{rec.root_cause_type}:{rec.before_repeat_rate}"),
                output_summary={
                    "cluster_id": rec.cluster_id,
                    "root_cause_type": rec.root_cause_type,
                    "recommended_action": rec.recommended_action[:160],
                },
                confidence_score=rec.confidence_score,
            )

        session.commit()

    overall_q = quality_summary["overall"]
    summary: Dict[str, object] = {
        "grievance_count": len(records),
        "embedding_backend": emb_res.backend_name,
        "category_macro_f1": clf_metrics.category_macro_f1,
        "sub_category_macro_f1": clf_metrics.sub_category_macro_f1,
        "issue_threads_count": len(threads),
        "clusters_count": len(clusters),
        "alerts_count": len(alerts),
        "recommendations_count": len(recommendations),
        "overall_repeat_rate": overall_q.repeat_rate,
        "overall_reopen_rate": overall_q.reopen_rate,
        "overall_sla_breach_rate": overall_q.sla_breach_rate,
        "time_to_detect_days": ttd_map,
        "shadow_mode": settings.shadow_mode,
        "model_version": settings.model_version,
    }
    if write_summary:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        (DATA_DIR / "pipeline_summary.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
    engine.dispose()
    logger.info("Pipeline completed successfully.")
    return summary


if __name__ == "__main__":
    run_full_pipeline()
