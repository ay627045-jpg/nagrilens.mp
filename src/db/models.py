"""SQLAlchemy ORM models for grievances, threads, clusters, alerts, interventions, and audit logs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class IssueThread(Base):
    """Group of duplicate or near-duplicate complaints forming a recurring issue thread."""

    __tablename__ = "issue_threads"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    department: Mapped[str] = mapped_column(String(64), index=True)
    district: Mapped[str] = mapped_column(String(64), index=True)
    block_ward: Mapped[str] = mapped_column(String(64), index=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    representative_text: Mapped[str] = mapped_column(Text)
    grievance_count: Mapped[int] = mapped_column(Integer, default=1)
    repeat_count: Mapped[int] = mapped_column(Integer, default=0)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RootCauseCluster(Base):
    """Spatio-temporal and semantic cluster mapped to a service-delivery root cause."""

    __tablename__ = "root_cause_clusters"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    department: Mapped[str] = mapped_column(String(64), index=True)
    district: Mapped[str] = mapped_column(String(64), index=True)
    block_ward: Mapped[str] = mapped_column(String(64), index=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    root_cause_type: Mapped[str] = mapped_column(String(64), index=True)
    root_cause_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    root_cause_reasoning: Mapped[str] = mapped_column(Text, default="")
    top_terms: Mapped[list[str]] = mapped_column(JSON, default=list)
    example_redacted_texts: Mapped[list[str]] = mapped_column(JSON, default=list)
    grievance_count: Mapped[int] = mapped_column(Integer, default=0)
    repeat_rate: Mapped[float] = mapped_column(Float, default=0.0)
    reopen_rate: Mapped[float] = mapped_column(Float, default=0.0)
    sla_breach_rate: Mapped[float] = mapped_column(Float, default=0.0)
    closed_repeat_n_days_rate: Mapped[float] = mapped_column(Float, default=0.0)
    trend_slope: Mapped[float] = mapped_column(Float, default=0.0)
    window_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    window_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    planted_pattern_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Grievance(Base):
    """De-identified citizen grievance record. Raw PII is never persisted."""

    __tablename__ = "grievances"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    redacted_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    inputs_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    pii_redacted_counts: Mapped[dict[str, int]] = mapped_column(JSON, default=dict)
    language: Mapped[Optional[str]] = mapped_column(String(16), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(64), index=True)
    sub_category: Mapped[str] = mapped_column(String(64), index=True)
    predicted_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    predicted_sub_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    department: Mapped[str] = mapped_column(String(64), index=True)
    district: Mapped[str] = mapped_column(String(64), index=True)
    block_ward: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    reopen_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    repeat_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    resolution_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    planted_pattern_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    thread_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("issue_threads.id"), nullable=True, index=True
    )
    cluster_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("root_cause_clusters.id"), nullable=True, index=True
    )

    __table_args__ = (
        Index("ix_grievance_dept_loc_time", "department", "district", "block_ward", "created_at"),
    )


class EmergingAlert(Base):
    """Emerging trend / anomaly alert for a service + aggregated location."""

    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    department: Mapped[str] = mapped_column(String(64), index=True)
    district: Mapped[str] = mapped_column(String(64), index=True)
    block_ward: Mapped[str] = mapped_column(String(64), index=True)
    alert_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    baseline_count: Mapped[float] = mapped_column(Float)
    observed_count: Mapped[int] = mapped_column(Integer)
    z_score: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(16), index=True)
    summary: Mapped[str] = mapped_column(Text)
    cluster_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("root_cause_clusters.id"), nullable=True
    )
    planted_pattern_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Intervention(Base):
    """Preventive intervention recommendation with officer decision and outcome tracking."""

    __tablename__ = "interventions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    cluster_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("root_cause_clusters.id"), index=True
    )
    alert_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("alerts.id"), nullable=True
    )
    department: Mapped[str] = mapped_column(String(64), index=True)
    district: Mapped[str] = mapped_column(String(64), index=True)
    block_ward: Mapped[str] = mapped_column(String(64), index=True)
    root_cause_type: Mapped[str] = mapped_column(String(64))
    recommended_action: Mapped[str] = mapped_column(Text)
    explanation: Mapped[str] = mapped_column(Text)
    confidence_score: Mapped[float] = mapped_column(Float)
    human_review_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="rule+retrieval")
    officer_decision: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    edited_action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    action_taken: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    action_status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    action_owner: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    due_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    before_repeat_rate: Mapped[float] = mapped_column(Float, default=0.0)
    after_repeat_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class AuditLog(Base):
    """Immutable audit trail for model predictions, recommendations, and officer decisions."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    model_version: Mapped[str] = mapped_column(String(64))
    inputs_hash: Mapped[str] = mapped_column(String(64), index=True)
    output_summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    human_review_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    officer_decision: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    officer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    shadow_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
