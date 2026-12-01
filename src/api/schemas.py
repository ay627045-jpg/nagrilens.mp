"""Pydantic response and request schemas for FastAPI endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class OverviewResponse(BaseModel):
    """High-level KPI summary for CM Helpline 181 shadow-mode intelligence."""

    total_grievances: int
    issue_threads_count: int
    clusters_count: int
    alerts_count: int
    interventions_total: int
    interventions_accepted: int
    interventions_closed: int
    overall_repeat_rate: float
    overall_reopen_rate: float
    overall_sla_breach_rate: float
    avg_close_days: float = 0.0
    sla_target_days: float = 7.0
    actions_closed_rate: float = 0.0
    deltas: Dict[str, float] = Field(default_factory=dict)
    category_macro_f1: Optional[float] = None
    sub_category_macro_f1: Optional[float] = None
    shadow_mode: bool
    model_version: str


class GeoPointResponse(BaseModel):
    """Aggregated block/ward geospatial summary (no individual-level data)."""

    district: str
    block_ward: str
    lat: float
    lon: float
    grievance_count: int
    repeat_rate: float
    reopen_rate: float
    alert_count: int
    top_department: str
    top_issue: str = ""


class TimeSeriesGeoPointResponse(BaseModel):
    """Time-sliced aggregated block/ward metrics for animated map trend slider."""

    period: str
    district: str
    block_ward: str
    lat: float
    lon: float
    grievance_count: int
    repeat_rate: float
    reopen_rate: float
    alert_count: int
    top_department: str
    top_issue: str


class HotspotResponse(BaseModel):
    """Priority-scored hotspot row for block/ward + department + category."""

    district: str
    block_ward: str
    department: str
    category: str
    grievance_count: int
    repeat_rate: float
    reopen_rate: float
    sla_breach_rate: float
    alert_count: int
    recency_days: int
    priority_score: float
    priority_tier: str
    latest_created_at: str


class ForecastResponse(BaseModel):
    """2-4 week expected repeat-complaint risk forecast per block/ward."""

    district: str
    block_ward: str
    department: str
    recent_14d_count: int
    baseline_14d_count: float
    forecast_next_28d_repeat_risk: float
    predicted_repeat_complaints_next_4w: int
    risk_tier: str
    trend_direction: str


class ImpactAnalysisResponse(BaseModel):
    """Before/after and Difference-in-Differences impact summary for an intervention."""

    intervention_id: str
    cluster_id: str
    department: str
    treated_block: str
    control_blocks: List[str]
    treated_before_rate: float
    treated_after_rate: Optional[float]
    control_before_rate: float
    control_after_rate: float
    did_effect_pp: Optional[float]
    weekly_series: List[Dict[str, object]]
    confidence_note: str


class GovernanceStatsResponse(BaseModel):
    """Aggregated PII redaction and audit log counts."""

    total_grievances: int
    pii_redacted_totals: Dict[str, int]
    total_audit_events: int
    shadow_mode: bool
    model_version: str


class ClusterSummaryResponse(BaseModel):
    """Summary of a recurring root-cause cluster."""

    id: str
    department: str
    district: str
    block_ward: str
    category: str
    root_cause_type: str
    root_cause_confidence: float
    root_cause_reasoning: str
    top_terms: List[str]
    example_redacted_texts: List[str]
    grievance_count: int
    repeat_rate: float
    reopen_rate: float
    sla_breach_rate: float
    closed_repeat_n_days_rate: float
    trend_slope: float
    window_start: Optional[datetime]
    window_end: Optional[datetime]


class WeeklyTrendPoint(BaseModel):
    """Weekly complaint volume for a cluster."""

    week_start: str
    count: int
    repeat_count: int


class ClusterDetailResponse(BaseModel):
    """Full drill-down for a root-cause cluster with redacted samples and trend."""

    cluster: ClusterSummaryResponse
    weekly_trend: List[WeeklyTrendPoint]
    linked_alerts: List[Dict[str, object]]
    linked_interventions: List[Dict[str, object]]


class AlertResponse(BaseModel):
    """Emerging issue anomaly alert."""

    id: str
    department: str
    district: str
    block_ward: str
    alert_date: datetime
    baseline_count: float
    observed_count: int
    z_score: float
    severity: str
    summary: str
    cluster_id: Optional[str]
    planted_pattern_id: Optional[str] = None
    pattern_start_date: Optional[datetime] = None
    time_to_detect_days: Optional[int] = None


class InterventionResponse(BaseModel):
    """Preventive intervention recommendation with mandatory human-review label."""

    id: str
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
    officer_decision: str
    edited_action: Optional[str]
    action_taken: Optional[str]
    action_status: str
    action_owner: Optional[str] = None
    due_date: Optional[datetime] = None
    before_repeat_rate: float
    after_repeat_rate: Optional[float]
    updated_at: datetime


class OfficerFeedbackRequest(BaseModel):
    """Officer decision & action-tracking payload."""

    officer_decision: Literal["accepted", "rejected", "edited"]
    edited_action: Optional[str] = Field(default=None, max_length=1000)
    action_taken: Optional[str] = Field(default=None, max_length=1000)
    action_status: Literal["pending", "in_progress", "closed"] = "in_progress"
    action_owner: Optional[str] = Field(default=None, max_length=128)
    due_date: Optional[datetime] = None
    after_repeat_rate: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    officer_notes: Optional[str] = Field(default=None, max_length=1000)


class AuditLogResponse(BaseModel):
    """Immutable audit record entry."""

    id: int
    timestamp: datetime
    event_type: str
    entity_id: str
    model_version: str
    inputs_hash: str
    confidence_score: Optional[float]
    human_review_required: bool
    officer_decision: Optional[str]
    officer_notes: Optional[str]
    shadow_mode: bool
