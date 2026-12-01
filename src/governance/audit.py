"""Immutable audit logger for model outputs and officer decisions."""

from __future__ import annotations

from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from src.config import get_settings
from src.db.models import AuditLog


def record_audit_event(
    session: Session,
    event_type: str,
    entity_id: str,
    inputs_hash: str,
    output_summary: Dict[str, Any],
    confidence_score: Optional[float] = None,
    officer_decision: Optional[str] = None,
    officer_notes: Optional[str] = None,
    model_version: Optional[str] = None,
) -> AuditLog:
    """Persist an immutable audit log record for model outputs or officer decisions."""
    settings = get_settings()
    entry = AuditLog(
        event_type=event_type,
        entity_id=entity_id,
        model_version=model_version or settings.model_version,
        inputs_hash=inputs_hash,
        output_summary=output_summary,
        confidence_score=confidence_score,
        human_review_required=True,
        officer_decision=officer_decision,
        officer_notes=officer_notes,
        shadow_mode=True,
    )
    session.add(entry)
    return entry
