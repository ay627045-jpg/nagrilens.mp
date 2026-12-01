"""REST API route handlers for Nagrilens MP."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import timedelta
from typing import Dict, Iterator, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from src.api.schemas import (
    AlertResponse,
    AuditLogResponse,
    ClusterDetailResponse,
    ClusterSummaryResponse,
    ForecastResponse,
    GeoPointResponse,
    GovernanceStatsResponse,
    HotspotResponse,
    ImpactAnalysisResponse,
    InterventionResponse,
    OfficerFeedbackRequest,
    OverviewResponse,
    TimeSeriesGeoPointResponse,
    WeeklyTrendPoint,
)
from src.config import DATA_DIR, get_settings
from src.data.synthetic_generator import BASE_START_DATE
from src.data.taxonomy import LOCATION_LOOKUP, PLANTED_PATTERNS, SLA_BY_DEPARTMENT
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
from src.intelligence.analytics import (
    GrievanceAnalyticsRow,
    compute_geospatial_timeseries,
    compute_intervention_did_impact,
    compute_priority_hotspots,
    compute_repeat_risk_forecast,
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


def _load_analytics_rows(
    db: Session,
    department: Optional[str] = None,
    district: Optional[str] = None,
) -> List[GrievanceAnalyticsRow]:
    stmt = select(
        Grievance.id,
        Grievance.department,
        Grievance.category,
        Grievance.sub_category,
        Grievance.district,
        Grievance.block_ward,
        Grievance.created_at,
        Grievance.closed_at,
        Grievance.status,
        Grievance.reopen_flag,
        Grievance.repeat_flag,
    )
    if department:
        stmt = stmt.where(Grievance.department == department)
    if district:
        stmt = stmt.where(Grievance.district == district)
    rows = db.execute(stmt).all()
    return [
        GrievanceAnalyticsRow(
            id=r[0],
            department=r[1],
            category=r[2],
            sub_category=r[3],
            district=r[4],
            block_ward=r[5],
            created_at=r[6],
            closed_at=r[7],
            status=r[8],
            reopen_flag=bool(r[9]),
            repeat_flag=bool(r[10]),
        )
        for r in rows
    ]


@router.get("/api/overview", response_model=OverviewResponse)
def get_overview(
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> OverviewResponse:
    """Return system-wide or role-scoped KPIs with period-over-period deltas."""
    settings = get_settings()
    g_rows = _load_analytics_rows(db, department=department, district=district)
    total_g = len(g_rows)

    th_stmt = select(func.count(IssueThread.id))
    cl_stmt = select(func.count(RootCauseCluster.id))
    al_stmt = select(EmergingAlert)
    iv_stmt = select(Intervention)
    for model, stmt in (
        (IssueThread, th_stmt),
        (RootCauseCluster, cl_stmt),
    ):
        pass
    if department:
        th_stmt = th_stmt.where(IssueThread.department == department)
        cl_stmt = cl_stmt.where(RootCauseCluster.department == department)
        al_stmt = al_stmt.where(EmergingAlert.department == department)
        iv_stmt = iv_stmt.where(Intervention.department == department)
    if district:
        th_stmt = th_stmt.where(IssueThread.district == district)
        cl_stmt = cl_stmt.where(RootCauseCluster.district == district)
        al_stmt = al_stmt.where(EmergingAlert.district == district)
        iv_stmt = iv_stmt.where(Intervention.district == district)

    threads_c = db.scalar(th_stmt) or 0
    clusters_c = db.scalar(cl_stmt) or 0
    alerts_all = db.scalars(al_stmt).all()
    alerts_c = len(alerts_all)
    iv_all = db.scalars(iv_stmt).all()
    int_total = len(iv_all)
    int_acc = sum(1 for iv in iv_all if iv.officer_decision in ("accepted", "edited"))
    int_closed = sum(1 for iv in iv_all if iv.action_status == "closed")

    repeat_c = sum(1 for g in g_rows if g.repeat_flag)
    reopen_c = sum(1 for g in g_rows if g.reopen_flag)

    close_durations = [
        max(0.0, (g.closed_at - g.created_at).total_seconds() / 86400.0)
        for g in g_rows
        if g.closed_at is not None
    ]
    avg_close = round(sum(close_durations) / len(close_durations), 2) if close_durations else 0.0
    sla_target = (
        float(SLA_BY_DEPARTMENT.get(department, 7))
        if department
        else round(sum(SLA_BY_DEPARTMENT.values()) / len(SLA_BY_DEPARTMENT), 1)
    )

    # Period-over-period delta: latest 30 days vs prior 30 days
    deltas: Dict[str, float] = {}
    if g_rows:
        max_dt = max(g.created_at for g in g_rows)
        c30 = max_dt - timedelta(days=30)
        c60 = max_dt - timedelta(days=60)
        cur = [g for g in g_rows if g.created_at >= c30]
        prev = [g for g in g_rows if c60 <= g.created_at < c30]
        if prev:
            cur_rep = sum(1 for g in cur if g.repeat_flag) / max(1, len(cur))
            prev_rep = sum(1 for g in prev if g.repeat_flag) / len(prev)
            cur_reo = sum(1 for g in cur if g.reopen_flag) / max(1, len(cur))
            prev_reo = sum(1 for g in prev if g.reopen_flag) / len(prev)
            cur_cls = [
                max(0.0, (g.closed_at - g.created_at).total_seconds() / 86400.0)
                for g in cur
                if g.closed_at is not None
            ]
            prev_cls = [
                max(0.0, (g.closed_at - g.created_at).total_seconds() / 86400.0)
                for g in prev
                if g.closed_at is not None
            ]
            cur_al = sum(1 for a in alerts_all if a.alert_date >= c30)
            prev_al = sum(1 for a in alerts_all if c60 <= a.alert_date < c30)

            deltas = {
                "grievances_pct": round(((len(cur) - len(prev)) / len(prev)) * 100.0, 1),
                "repeat_rate_pp": round((cur_rep - prev_rep) * 100.0, 1),
                "reopen_rate_pp": round((cur_reo - prev_reo) * 100.0, 1),
                "alerts_diff": float(cur_al - prev_al),
                "avg_close_diff": round(
                    (sum(cur_cls) / max(1, len(cur_cls))) - (sum(prev_cls) / max(1, len(prev_cls))),
                    2,
                ),
            }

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
        avg_close_days=avg_close,
        sla_target_days=sla_target,
        actions_closed_rate=round(int_closed / max(1, int_acc), 4) if int_acc else 0.0,
        deltas=deltas,
        category_macro_f1=cat_f1,
        sub_category_macro_f1=sub_f1,
        shadow_mode=settings.shadow_mode,
        model_version=settings.model_version,
    )


@router.get("/api/geospatial", response_model=List[GeoPointResponse])
def get_geospatial(
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[GeoPointResponse]:
    """Return aggregated district/block-ward metrics joined to block centroids."""
    g_rows = _load_analytics_rows(db, department=department, district=district)

    al_stmt = select(EmergingAlert.district, EmergingAlert.block_ward)
    if department:
        al_stmt = al_stmt.where(EmergingAlert.department == department)
    if district:
        al_stmt = al_stmt.where(EmergingAlert.district == district)
    alert_rows = db.execute(al_stmt).all()
    alert_counts: Counter[tuple[str, str]] = Counter((d, b) for d, b in alert_rows)

    grouped: Dict[tuple[str, str], List[GrievanceAnalyticsRow]] = defaultdict(list)
    for g in g_rows:
        grouped[(g.district, g.block_ward)].append(g)

    points: List[GeoPointResponse] = []
    for (dist, blk), items in sorted(grouped.items()):
        centroid = LOCATION_LOOKUP.get((dist, blk))
        if centroid is None:
            continue
        n = len(items)
        top_dept = Counter(x.department for x in items).most_common(1)[0][0]
        top_issue = Counter(x.sub_category for x in items).most_common(1)[0][0]
        points.append(
            GeoPointResponse(
                district=dist,
                block_ward=blk,
                lat=centroid.lat,
                lon=centroid.lon,
                grievance_count=n,
                repeat_rate=round(sum(1 for x in items if x.repeat_flag) / n, 4),
                reopen_rate=round(sum(1 for x in items if x.reopen_flag) / n, 4),
                alert_count=alert_counts.get((dist, blk), 0),
                top_department=top_dept,
                top_issue=top_issue,
            )
        )
    return points


@router.get("/api/geospatial/timeseries", response_model=List[TimeSeriesGeoPointResponse])
def get_geospatial_timeseries(
    granularity: str = Query(default="month", pattern="^(month|week)$"),
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[TimeSeriesGeoPointResponse]:
    """Return time-sliced block/ward metrics for animated trend map."""
    g_rows = _load_analytics_rows(db, department=department, district=district)
    al_stmt = select(EmergingAlert.alert_date, EmergingAlert.district, EmergingAlert.block_ward)
    if department:
        al_stmt = al_stmt.where(EmergingAlert.department == department)
    if district:
        al_stmt = al_stmt.where(EmergingAlert.district == district)
    alert_periods: Counter[tuple[str, str, str]] = Counter()
    for dt, dist, blk in db.execute(al_stmt).all():
        if granularity == "week":
            yr, wk, _ = dt.isocalendar()
            p = f"{yr}-W{wk:02d}"
        else:
            p = dt.strftime("%Y-%m")
        alert_periods[(p, dist, blk)] += 1

    raw = compute_geospatial_timeseries(g_rows, alert_periods, granularity=granularity)
    return [TimeSeriesGeoPointResponse(**item) for item in raw]


@router.get("/api/hotspots", response_model=List[HotspotResponse])
def get_hotspots(
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[HotspotResponse]:
    """Return priority-scored hotspots across block/ward, department, and category."""
    g_rows = _load_analytics_rows(db, department=department, district=district)
    if category:
        g_rows = [g for g in g_rows if g.category == category]
    al_rows = db.execute(
        select(EmergingAlert.district, EmergingAlert.block_ward, EmergingAlert.department)
    ).all()
    al_counts: Counter[tuple[str, str, str]] = Counter((d, b, dept) for d, b, dept in al_rows)
    items = compute_priority_hotspots(g_rows, al_counts)
    return [HotspotResponse(**item) for item in items]


@router.get("/api/forecast", response_model=List[ForecastResponse])
def get_forecast(
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[ForecastResponse]:
    """Return 2-4 week expected repeat-risk forecast per block/ward."""
    g_rows = _load_analytics_rows(db, department=department, district=district)
    rows = compute_repeat_risk_forecast(g_rows)[:limit]
    return [ForecastResponse(**item) for item in rows]


@router.get("/api/impact/{intervention_id}", response_model=ImpactAnalysisResponse)
def get_intervention_impact(
    intervention_id: str,
    db: Session = Depends(get_db),
) -> ImpactAnalysisResponse:
    """Compute before/after and Difference-in-Differences comparison vs. control wards."""
    iv = db.get(Intervention, intervention_id)
    if iv is None:
        raise HTTPException(status_code=404, detail="Intervention not found")
    g_rows = _load_analytics_rows(db, department=iv.department)
    all_ivs = db.scalars(select(Intervention)).all()
    intervened_blocks = {(x.district, x.block_ward) for x in all_ivs}
    res = compute_intervention_did_impact(
        intervention_id=iv.id,
        cluster_id=iv.cluster_id,
        department=iv.department,
        treated_district=iv.district,
        treated_block=iv.block_ward,
        before_repeat_rate=iv.before_repeat_rate,
        after_repeat_rate=iv.after_repeat_rate,
        action_status=iv.action_status,
        rows=g_rows,
        intervened_blocks=intervened_blocks,
    )
    return ImpactAnalysisResponse(**res)


@router.get("/api/governance/stats", response_model=GovernanceStatsResponse)
def get_governance_stats(db: Session = Depends(get_db)) -> GovernanceStatsResponse:
    """Return aggregated PII redaction counts and audit summary."""
    settings = get_settings()
    counts_rows = db.scalars(select(Grievance.pii_redacted_counts)).all()
    totals: Dict[str, int] = {"phone": 0, "aadhaar": 0, "name": 0, "address": 0, "email": 0, "id": 0}
    for c in counts_rows:
        if isinstance(c, dict):
            for k in totals:
                totals[k] += int(c.get(k, 0))
    audit_count = db.scalar(select(func.count(AuditLog.id))) or 0
    return GovernanceStatsResponse(
        total_grievances=len(counts_rows),
        pii_redacted_totals=totals,
        total_audit_events=audit_count,
        shadow_mode=settings.shadow_mode,
        model_version=settings.model_version,
    )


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
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    limit: int = Query(default=40, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[Dict[str, object]]:
    """Return top duplicate/near-duplicate issue threads."""
    stmt = select(IssueThread)
    if department:
        stmt = stmt.where(IssueThread.department == department)
    if district:
        stmt = stmt.where(IssueThread.district == district)
    threads = db.scalars(stmt.order_by(desc(IssueThread.grievance_count)).limit(limit)).all()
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
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
) -> List[AlertResponse]:
    """Return emerging-issue anomaly alerts with onset & time-to-detect."""
    stmt = select(EmergingAlert)
    if severity:
        stmt = stmt.where(EmergingAlert.severity == severity)
    if department:
        stmt = stmt.where(EmergingAlert.department == department)
    if district:
        stmt = stmt.where(EmergingAlert.district == district)
    stmt = stmt.order_by(desc(EmergingAlert.z_score), desc(EmergingAlert.alert_date)).limit(limit)
    alerts = db.scalars(stmt).all()

    pat_map = {p.pattern_id: p for p in PLANTED_PATTERNS}
    out: List[AlertResponse] = []
    for a in alerts:
        p_start = None
        ttd = None
        if a.planted_pattern_id and a.planted_pattern_id in pat_map:
            pat = pat_map[a.planted_pattern_id]
            p_start = BASE_START_DATE + timedelta(days=pat.start_day)
            ttd = max(0, (a.alert_date.date() - p_start.date()).days)
        else:
            # Estimate baseline onset 3 days before spike alert when unplanted
            p_start = a.alert_date - timedelta(days=3)
            ttd = 3
        out.append(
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
                planted_pattern_id=a.planted_pattern_id,
                pattern_start_date=p_start,
                time_to_detect_days=ttd,
            )
        )
    return out


@router.get("/api/resolution-quality")
def get_resolution_quality(
    repeat_window_days: int = Query(default=14, ge=1, le=90),
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, object]:
    """Return resolution-quality signals across departments and top hotspot blocks."""
    stmt = select(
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
        Grievance.category,
    )
    if department:
        stmt = stmt.where(Grievance.department == department)
    if district:
        stmt = stmt.where(Grievance.district == district)
    rows = db.execute(stmt).all()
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
    res = compute_resolution_quality(items, repeat_window_days=repeat_window_days)
    top_locs = sorted(
        res["by_location"],  # type: ignore[arg-type]
        key=lambda x: x.closed_repeated_within_n_days_rate,
        reverse=True,
    )[:20]

    # Category-level reopen breakdown
    cat_counts: Dict[str, List[bool]] = defaultdict(list)
    for r in rows:
        cat_counts[r[10]].append(bool(r[8]))
    reopen_by_category = [
        {
            "category": cat,
            "total": len(vals),
            "reopened": sum(1 for v in vals if v),
            "reopen_rate": round(sum(1 for v in vals if v) / max(1, len(vals)), 4),
        }
        for cat, vals in sorted(cat_counts.items())
    ]

    return {
        "overall": res["overall"].__dict__,  # type: ignore[union-attr]
        "by_department": [d.__dict__ for d in res["by_department"]],  # type: ignore[attr-defined]
        "top_hotspot_locations": [l.__dict__ for l in top_locs],
        "reopen_by_category": reopen_by_category,
        "repeat_window_days": res["repeat_window_days"],
    }


@router.get("/api/interventions", response_model=List[InterventionResponse])
def list_interventions(
    decision: Optional[str] = Query(default=None),
    department: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
) -> List[InterventionResponse]:
    """List preventive intervention recommendations with mandatory human-review label."""
    stmt = select(Intervention)
    if decision:
        stmt = stmt.where(Intervention.officer_decision == decision)
    if department:
        stmt = stmt.where(Intervention.department == department)
    if district:
        stmt = stmt.where(Intervention.district == district)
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
            action_owner=iv.action_owner,
            due_date=iv.due_date,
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
    clean_owner = redact_text(payload.action_owner).redacted_text if payload.action_owner else None

    iv.officer_decision = payload.officer_decision
    if clean_edited is not None:
        iv.edited_action = clean_edited
    if clean_action is not None:
        iv.action_taken = clean_action
    if clean_owner is not None:
        iv.action_owner = clean_owner
    if payload.due_date is not None:
        iv.due_date = payload.due_date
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
            "action_owner": iv.action_owner,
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
        action_owner=iv.action_owner,
        due_date=iv.due_date,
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
