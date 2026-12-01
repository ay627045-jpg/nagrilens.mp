"""Unit tests for shadow-mode guardrails, audit logging, and API endpoints."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from scripts.run_pipeline import run_full_pipeline
from src.api import routes as api_routes
from src.api.main import create_app
from src.config import Settings
from src.db.session import build_engine, create_session_factory
from src.governance.guardrails import (
    GuardrailViolation,
    assert_no_individual_pii_exposure,
    assert_recommendation_guardrails,
    enforce_shadow_mode,
)
from src.privacy.redactor import contains_unredacted_numeric_pii


class TestGuardrailsAndAPI(unittest.TestCase):
    """Verify shadow-mode enforcement, PII blocking, and API feedback audit trail."""

    def test_shadow_mode_cannot_be_disabled(self) -> None:
        unsafe = Settings(shadow_mode=False)
        with self.assertRaises(GuardrailViolation):
            enforce_shadow_mode(unsafe)

    def test_recommendation_guardrails_require_human_review_and_explanation(self) -> None:
        with self.assertRaises(GuardrailViolation):
            assert_recommendation_guardrails(
                {"human_review_required": False, "explanation": "ok", "confidence_score": 0.8}
            )
        with self.assertRaises(GuardrailViolation):
            assert_recommendation_guardrails(
                {"human_review_required": True, "explanation": "", "confidence_score": 0.8}
            )
        with self.assertRaises(GuardrailViolation):
            assert_no_individual_pii_exposure("Call 9876543210")

    def test_public_snapshot_has_zero_unredacted_pii(self) -> None:
        snap_path = Path(__file__).resolve().parent.parent / "public" / "data" / "snapshot.json"
        if not snap_path.exists():
            self.skipTest("public/data/snapshot.json not yet exported")
        import json

        data = json.loads(snap_path.read_text(encoding="utf-8"))
        for cl in data.get("clusters", []):
            for txt in cl.get("example_redacted_texts", []):
                self.assertFalse(contains_unredacted_numeric_pii(txt), f"PII leak in cluster sample: {txt}")
        for th in data.get("threads", []):
            self.assertFalse(
                contains_unredacted_numeric_pii(th.get("representative_text", "")),
                "PII leak in thread representative_text",
            )

    def test_api_end_to_end_and_audit_log(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_url = f"sqlite:///{(Path(tmpdir) / 'api_test.db').as_posix()}"
            run_full_pipeline(
                total_count=400,
                use_fast_embeddings=True,
                database_url=db_url,
                write_summary=False,
            )

            # Point API route session factory to temporary test database
            eng = build_engine(db_url)
            try:
                api_routes._SessionFactory = create_session_factory(eng)
                app = create_app(initialize_default_db=False)
                with TestClient(app) as client:
                    health = client.get("/health")
                    self.assertEqual(health.status_code, 200)
                    self.assertTrue(health.json()["shadow_mode"])

                    overview = client.get("/api/overview")
                    self.assertEqual(overview.status_code, 200)
                    self.assertEqual(overview.json()["total_grievances"], 400)

                    ivs = client.get("/api/interventions").json()
                    if ivs:
                        iv_id = ivs[0]["id"]
                        self.assertTrue(ivs[0]["human_review_required"])
                        fb = client.post(
                            f"/api/interventions/{iv_id}/feedback",
                            json={
                                "officer_decision": "accepted",
                                "action_taken": "Dispatched team; caller mobile +91 9876543210",
                                "action_status": "closed",
                                "after_repeat_rate": 0.12,
                                "officer_notes": "Verified",
                            },
                        )
                        self.assertEqual(fb.status_code, 200)
                        data = fb.json()
                        self.assertEqual(data["officer_decision"], "accepted")
                        self.assertEqual(data["action_status"], "closed")
                        # Ensure officer free-text note PII was also redacted
                        self.assertNotIn("9876543210", data["action_taken"])

                        logs = client.get("/api/audit-logs").json()
                        self.assertTrue(
                            any(l["event_type"] == "officer_decision" and l["entity_id"] == iv_id for l in logs)
                        )
            finally:
                api_routes._SessionFactory = None
                eng.dispose()


if __name__ == "__main__":
    unittest.main()
