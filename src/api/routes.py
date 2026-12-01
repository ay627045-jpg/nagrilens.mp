"""REST API route handlers for Nagrilens MP."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from typing import Dict, Iterator, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from src.api.schemas import (
    AlertResponse,
    AuditLogResponse,
    ClusterDetailResponse,
    ClusterSummaryResponse,
    GeoPointResponse,
    InterventionResponse,
    OfficerFeedbackRequest,
    OverviewResponse,
    WeeklyTrendPoint,
)
from src.config import DATA_DIR, get_settings
from src.data.taxonomy import LOCATION_LOOKUP
from src.db.models import (
    AuditLog,
    EmergingAlert,
    Grievance,
    Intervention,
    IssueThread,
    RootCauseCluster,
)
from src.db.session import build_engine, create_session_factory
from src.governance.audit import record_audit_event
from src.governance.guardrails import (
    assert_no_individual_pii_exposure,
    enforce_shadow_mode,
)
from src.intelligence.resolution_quality import QualityInputItem, compute_resolution_quality
from src.privacy.redactor import compute_inputs_hash, redact_text


router = APIRouter()
_SessionFactory = None


def get_db() -> Iterator[Session]:
    """Yield a SQLAlchemy database session per request."""
    global _SessionFactory
    if _SessionFactory is None:
        _SessionFactory = create_session_factory(build_engine())
    session = _SessionFactory()
    try:
        yield session
    finally:
        session.close()


@router.get("/health")
def health_check() -> Dict[str, object]:
    """Return service health and shadow-mode status."""
    settings = get_settings()
    enforce_shadow_mode(settings)
    return {
        "status": "ok",
        "shadow_mode": settings.shadow_mode,
        "model_version": settings.model_version,
    }


@router.get("/api/overview", response_model=OverviewResponse)
def get_overview(db: Session = Depends(get_db)) -> OverviewResponse:
    """Return system-wide KPIs (aggregated only)."""
    settings = get_settings()
    total_g = db.scalar(select(func.count(Grievance.id))) or 0
    threads_c = db.scalar(select(func.count(IssueThread.id))) or 0
    clusters_c = db.scalar(select(func.count(RootCauseCluster.id))) or 0
    alerts_c = db.scalar(select(func.count(EmergingAlert.id))) or 0
    int_total = db.scalar(select(func.count(Intervention.id))) or 0
    int_acc = (
        db.scalar(
            select(func.count(Intervention.id)).where(
                Intervention.officer_decision.in_(["accepted", "edited"])
            )
        )
        or 0
    )
    int_closed = (
        db.scalar(
            select(func.count(Intervention.id)).where(Intervention.action_status == "closed")
        )
        or 0
    )

    repeat_c = (
        db.scalar(select(func.count(Grievance.id)).where(Grievance.repeat_flag.is_(True))) or 0
    )
    reopen_c = (
        db.scalar(select(func.count(Grievance.id)).where(Grievance.reopen_flag.is_(True))) or 0
    )

    summary_path = DATA_DIR / "pipeline_summary.json"
    cat_f1 = sub_f1 = sla_rate = None
    if summary_path.exists():
        meta = json.loads(summary_path.read_text(encoding="utf-8"))
        cat_f1 = meta.get("category_macro_f1")
        sub_f1 = meta.get("sub_category_macro_f1")
        sla_rate = meta.get("overall_sla_breach_rate")

    return OverviewResponse(
        total_grievances=total_g,
        issue_threads_count=threads_c,
        clusters_count=clusters_c,
        alerts_count=alerts_c,
        interventions_total=int_total,
        interventions_accepted=int_acc,
        interventions_closed=int_closed,
        overall_repeat_rate=round(repeat_c / max(1, total_g), 4),
        overall_reopen_rate=round(reopen_c / max(1, total_g), 4),
        overall_sla_breach_rate=float(sla_rate or 0.0),
        category_macro_f1=cat_f1,
        sub_category_macro_f1=sub_f1,
        shadow_mode=settings.shadow_mode,
        model_version=settings.model_version,
    )


@router.get("/api/geospatial", response_model=List[GeoPointResponse])
def get_geospatial(db: Session = Depends(get_db)) -> List[GeoPointResponse]:
    """Return aggregated district/block-ward metrics joined to block centroids."""
    rows = db.execute(
        select(
            Grievance.district,
            Grievance.block_ward,
            Grievance.department,
            Grievance.repeat_flag,
            Grievance.reopen_flag,
        )
    ).all()

    alert_rows = db.execute(
        select(EmergingAlert.district, EmergingAlert.block_ward)
    ).all()
    alert_counts: Counter[tuple[str, str]] = Counter((d, b) for d, b in alert_rows)

    grouped: Dict[tuple[str, str], List[tuple[str, bool, bool]]] = defaultdict(list)
    for dist, blk, dept, rep, reo in rows:
        grouped[(dist, blk)].append((dept, bool(rep), bool(reo)))

    points: List[GeoPointResponse] = []
    for (dist, blk), items in sorted(grouped.items()):
        centroid = LOCATION_LOOKUP.get((dist, blk))
        if centroid is None:
            continue
        n = len(items)
        top_dept = Counter(x[0] for x in items).most_common(1)[0][0]
        points.append(
            GeoPointResponse(
                district=dist,
                block_ward=blk,
                lat=centroid.lat,
                lon=centroid.lon,
                grievance_count=n,
                repeat_rate=round(sum(1 for x in items if x[1]) / n, 4),
                reopen_rate=round(sum(1 for x in items if x[2]) / n, 4),
                alert_count=alert_counts.get((dist, blk), 0),
                top_department=top_dept,
            )
        )
    return points


@router.get("/api/clusters", response_model=List[ClusterSummaryResponse])
def list_clusters(
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    root_cause_type: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[ClusterSummaryResponse]:
    """List detected recurring root-cause clusters."""
    stmt = select(RootCauseCluster)
    if department:
        stmt = stmt.where(RootCauseCluster.department == department)
    if district:
        stmt = stmt.where(RootCauseCluster.district == district)
    if root_cause_type:
        stmt = stmt.where(RootCauseCluster.root_cause_type == root_cause_type)
    stmt = stmt.order_by(desc(RootCauseCluster.repeat_rate), desc(RootCauseCluster.grievance_count)).limit(limit)

    clusters = db.scalars(stmt).all()
    results: List[ClusterSummaryResponse] = []
    for cl in clusters:
        for txt in cl.example_redacted_texts or []:
            assert_no_individual_pii_exposure(txt)
        results.append(
            ClusterSummaryResponse(
                id=cl.id,
                department=cl.department,
                district=cl.district,
                block_ward=cl.block_ward,
                category=cl.category,
                root_cause_type=cl.root_cause_type,
                root_cause_confidence=cl.root_cause_confidence,
                root_cause_reasoning=cl.root_cause_reasoning,
                top_terms=list(cl.top_terms or []),
                example_redacted_texts=list(cl.example_redacted_texts or []),
                grievance_count=cl.grievance_count,
                repeat_rate=cl.repeat_rate,
                reopen_rate=cl.reopen_rate,
                sla_breach_rate=cl.sla_breach_rate,
                closed_repeat_n_days_rate=cl.closed_repeat_n_days_rate,
                trend_slope=cl.trend_slope,
                window_start=cl.window_start,
                window_end=cl.window_end,
            )
        )
    return results


@router.get("/api/clusters/{cluster_id}", response_model=ClusterDetailResponse)
def get_cluster_detail(cluster_id: str, db: Session = Depends(get_db)) -> ClusterDetailResponse:
    """Return cluster detail, weekly trend, linked alerts, and recommendations."""
    cl = db.get(RootCauseCluster, cluster_id)
    if cl is None:
        raise HTTPException(status_code=404, detail="Cluster not found")

    grievances = db.scalars(
        select(Grievance).where(Grievance.cluster_id == cluster_id).order_by(Grievance.created_at)
    ).all()

    weekly_buckets: Dict[str, List[bool]] = defaultdict(list)
    for g in grievances:
        iso_year, iso_week, _ = g.created_at.isocalendar()
        key = f"{iso_year}-W{iso_week:02d}"
        weekly_buckets[key].append(bool(g.repeat_flag))

    weekly_trend = [
        WeeklyTrendPoint(
            week_start=wk,
            count=len(flags),
            repeat_count=sum(1 for f in flags if f),
        )
        for wk, flags in sorted(weekly_buckets.items())
    ]

    alerts = db.scalars(
        select(EmergingAlert).where(EmergingAlert.cluster_id == cluster_id)
    ).all()
    interventions = db.scalars(
        select(Intervention).where(Intervention.cluster_id == cluster_id)
    ).all()

    return ClusterDetailResponse(
        cluster=ClusterSummaryResponse(
            id=cl.id,
            department=cl.department,
            district=cl.district,
            block_ward=cl.block_ward,
            category=cl.category,
            root_cause_type=cl.root_cause_type,
            root_cause_confidence=cl.root_cause_confidence,
            root_cause_reasoning=cl.root_cause_reasoning,
            top_terms=list(cl.top_terms or []),
            example_redacted_texts=list(cl.example_redacted_texts or []),
            grievance_count=cl.grievance_count,
            repeat_rate=cl.repeat_rate,
            reopen_rate=cl.reopen_rate,
            sla_breach_rate=cl.sla_breach_rate,
            closed_repeat_n_days_rate=cl.closed_repeat_n_days_rate,
            trend_slope=cl.trend_slope,
            window_start=cl.window_start,
            window_end=cl.window_end,
        ),
        weekly_trend=weekly_trend,
        linked_alerts=[
            {
                "id": a.id,
                "alert_date": a.alert_date.isoformat(),
                "severity": a.severity,
                "z_score": a.z_score,
                "summary": a.summary,
            }
            for a in alerts
        ],
        linked_interventions=[
            {
                "id": iv.id,
                "recommended_action": iv.recommended_action,
                "confidence_score": iv.confidence_score,
                "human_review_required": iv.human_review_required,
                "officer_decision": iv.officer_decision,
                "action_status": iv.action_status,
            }
            for iv in interventions
        ],
    )


@router.get("/api/threads")
def list_threads(
    limit: int = Query(default=40, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[Dict[str, object]]:
    """Return top duplicate/near-duplicate issue threads."""
    threads = db.scalars(
        select(IssueThread).order_by(desc(IssueThread.grievance_count)).limit(limit)
    ).all()
    return [
        {
            "id": th.id,
            "department": th.department,
            "district": th.district,
            "block_ward": th.block_ward,
            "category": th.category,
            "representative_text": th.representative_text,
            "grievance_count": th.grievance_count,
            "repeat_count": th.repeat_count,
            "first_seen_at": th.first_seen_at.isoformat(),
            "last_seen_at": th.last_seen_at.isoformat(),
        }
        for th in threads
    ]


@router.get("/api/alerts", response_model=List[AlertResponse])
def list_alerts(
    severity: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
) -> List[AlertResponse]:
    """Return emerging-issue anomaly alerts."""
    stmt = select(EmergingAlert)
    if severity:
        stmt = stmt.where(EmergingAlert.severity == severity)
    stmt = stmt.order_by(desc(EmergingAlert.z_score), desc(EmergingAlert.alert_date)).limit(limit)
    alerts = db.scalars(stmt).all()
    return [
        AlertResponse(
            id=a.id,
            department=a.department,
            district=a.district,
            block_ward=a.block_ward,
            alert_date=a.alert_date,
            baseline_count=a.baseline_count,
            observed_count=a.observed_count,
            z_score=a.z_score,
            severity=a.severity,
            summary=a.summary,
            cluster_id=a.cluster_id,
        )
        for a in alerts
    ]


@router.get("/api/resolution-quality")
def get_resolution_quality(db: Session = Depends(get_db)) -> Dict[str, object]:
    """Return resolution-quality signals across departments and top hotspot blocks."""
    rows = db.execute(
        select(
            Grievance.id,
            Grievance.department,
            Grievance.district,
            Grievance.block_ward,
            Grievance.sub_category,
            Grievance.created_at,
            Grievance.closed_at,
            Grievance.status,
            Grievance.reopen_flag,
            Grievance.repeat_flag,
        )
    ).all()
    items = [
        QualityInputItem(
            id=r[0],
            department=r[1],
            district=r[2],
            block_ward=r[3],
            sub_category=r[4],
            created_at=r[5],
            closed_at=r[6],
            status=r[7],
            reopen_flag=bool(r[8]),
            repeat_flag=bool(r[9]),
        )
        for r in rows
    ]
    res = compute_resolution_quality(items, repeat_window_days=get_settings().repeat_window_days)
    top_locs = sorted(
        res["by_location"],  # type: ignore[arg-type]
        key=lambda x: x.closed_repeated_within_n_days_rate,
        reverse=True,
    )[:15]
    return {
        "overall": res["overall"].__dict__,  # type: ignore[union-attr]
        "by_department": [d.__dict__ for d in res["by_department"]],  # type: ignore[attr-defined]
        "top_hotspot_locations": [l.__dict__ for l in top_locs],
        "repeat_window_days": res["repeat_window_days"],
    }


@router.get("/api/interventions", response_model=List[InterventionResponse])
def list_interventions(
    decision: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
) -> List[InterventionResponse]:
    """List preventive intervention recommendations with mandatory human-review label."""
    stmt = select(Intervention)
    if decision:
        stmt = stmt.where(Intervention.officer_decision == decision)
    stmt = stmt.order_by(desc(Intervention.before_repeat_rate)).limit(limit)
    rows = db.scalars(stmt).all()
    return [
        InterventionResponse(
            id=iv.id,
            cluster_id=iv.cluster_id,
            alert_id=iv.alert_id,
            department=iv.department,
            district=iv.district,
            block_ward=iv.block_ward,
            root_cause_type=iv.root_cause_type,
            recommended_action=iv.recommended_action,
            explanation=iv.explanation,
            confidence_score=iv.confidence_score,
            human_review_required=iv.human_review_required,
            source=iv.source,
            officer_decision=iv.officer_decision,
            edited_action=iv.edited_action,
            action_taken=iv.action_taken,
            action_status=iv.action_status,
            before_repeat_rate=iv.before_repeat_rate,
            after_repeat_rate=iv.after_repeat_rate,
            updated_at=iv.updated_at,
        )
        for iv in rows
    ]


@router.post("/api/interventions/{intervention_id}/feedback", response_model=InterventionResponse)
def submit_officer_feedback(
    intervention_id: str,
    payload: OfficerFeedbackRequest,
    db: Session = Depends(get_db),
) -> InterventionResponse:
    """Record officer Accept/Reject/Edit decision and action closure in shadow mode."""
    settings = get_settings()
    enforce_shadow_mode(settings)

    iv = db.get(Intervention, intervention_id)
    if iv is None:
        raise HTTPException(status_code=404, detail="Intervention not found")

    if payload.officer_decision == "edited" and not (payload.edited_action or "").strip():
        raise HTTPException(
            status_code=400, detail="edited_action is required when decision is 'edited'."
        )

    # Redact any accidental PII in officer free-text notes before persistence
    clean_notes = redact_text(payload.officer_notes).redacted_text if payload.officer_notes else None
    clean_action = redact_text(payload.action_taken).redacted_text if payload.action_taken else None
    clean_edited = redact_text(payload.edited_action).redacted_text if payload.edited_action else None

    iv.officer_decision = payload.officer_decision
    if clean_edited is not None:
        iv.edited_action = clean_edited
    if clean_action is not None:
        iv.action_taken = clean_action
    iv.action_status = payload.action_status
    if payload.after_repeat_rate is not None:
        iv.after_repeat_rate = payload.after_repeat_rate

    record_audit_event(
        session=db,
        event_type="officer_decision",
        entity_id=iv.id,
        inputs_hash=compute_inputs_hash(
            f"{iv.id}:{payload.officer_decision}:{payload.action_status}:{clean_action or ''}"
        ),
        output_summary={
            "cluster_id": iv.cluster_id,
            "action_status": iv.action_status,
            "before_repeat_rate": iv.before_repeat_rate,
            "after_repeat_rate": iv.after_repeat_rate,
        },
        confidence_score=iv.confidence_score,
        officer_decision=payload.officer_decision,
        officer_notes=clean_notes,
    )

    db.commit()
    db.refresh(iv)

    return InterventionResponse(
        id=iv.id,
        cluster_id=iv.cluster_id,
        alert_id=iv.alert_id,
        department=iv.department,
        district=iv.district,
        block_ward=iv.block_ward,
        root_cause_type=iv.root_cause_type,
        recommended_action=iv.recommended_action,
        explanation=iv.explanation,
        confidence_score=iv.confidence_score,
        human_review_required=iv.human_review_required,
        source=iv.source,
        officer_decision=iv.officer_decision,
        edited_action=iv.edited_action,
        action_taken=iv.action_taken,
        action_status=iv.action_status,
        before_repeat_rate=iv.before_repeat_rate,
        after_repeat_rate=iv.after_repeat_rate,
        updated_at=iv.updated_at,
    )


@router.get("/api/audit-logs", response_model=List[AuditLogResponse])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[AuditLogResponse]:
    """Return recent immutable shadow-mode audit logs."""
    logs = db.scalars(select(AuditLog).order_by(desc(AuditLog.id)).limit(limit)).all()
    return [
        AuditLogResponse(
            id=lg.id,
            timestamp=lg.timestamp,
            event_type=lg.event_type,
            entity_id=lg.entity_id,
            model_version=lg.model_version,
            inputs_hash=lg.inputs_hash,
            confidence_score=lg.confidence_score,
            human_review_required=lg.human_review_required,
            officer_decision=lg.officer_decision,
            officer_notes=lg.officer_notes,
            shadow_mode=lg.shadow_mode,
        )
        for lg in logs
    ]
