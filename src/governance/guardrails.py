"""Guardrails enforcing shadow mode, privacy aggregation, and mandatory human review."""

from __future__ import annotations

from typing import Any, Mapping

from src.config import Settings
from src.privacy.redactor import contains_unredacted_numeric_pii


class GuardrailViolation(RuntimeError):
    """Raised when an operation attempts to bypass shadow mode or privacy guardrails."""


def enforce_shadow_mode(settings: Settings) -> None:
    """Ensure the system operates strictly in recommend-and-log shadow mode."""
    if not settings.shadow_mode:
        raise GuardrailViolation(
            "Shadow mode must remain enabled: automated ticket or officer actions are prohibited."
        )


def assert_recommendation_guardrails(payload: Mapping[str, Any]) -> None:
    """Validate that every recommendation has explanation, confidence, and human review flag."""
    if payload.get("human_review_required") is not True:
        raise GuardrailViolation("Every recommendation must set human_review_required=True.")
    explanation = str(payload.get("explanation", "")).strip()
    if not explanation:
        raise GuardrailViolation("Every recommendation must include a non-empty explanation.")
    conf = payload.get("confidence_score")
    if conf is None or not (0.0 <= float(conf) <= 1.0):
        raise GuardrailViolation("confidence_score must be within [0.0, 1.0].")


def assert_no_individual_pii_exposure(text: str) -> None:
    """Verify aggregated/redacted UI & API strings contain no raw phone or Aadhaar digits."""
    if contains_unredacted_numeric_pii(text):
        raise GuardrailViolation("Blocked unredacted numeric PII in outbound payload.")
