"""Unit and integration tests for upgraded dashboard services and API extensions."""

from __future__ import annotations

import io
import tempfile
import unittest
from pathlib import Path

import openpyxl
import pandas as pd
from fastapi.testclient import TestClient

from dashboard.components.theme import dataframe_to_excel_bytes
from dashboard.services.i18n import format_cluster_summary, t
from dashboard.services.search_parser import parse_nl_query
from scripts.run_pipeline import run_full_pipeline
from src.api import routes as api_routes
from src.api.main import create_app
from src.db.session import build_engine, create_session_factory


class TestDashboardServices(unittest.TestCase):
    """Verify NL query parser, bilingual i18n, and Excel export."""

    def test_nl_search_parser(self) -> None:
        parsed = parse_nl_query("Indore water supply repeat complaints last 30 days")
        self.assertEqual(parsed.district, "Indore")
        self.assertEqual(parsed.department, "PHED")
        self.assertEqual(parsed.category, "Drinking Water Supply")
        self.assertEqual(parsed.metric_focus, "repeat_rate")
        self.assertEqual(parsed.days_window, 30)

    def test_bilingual_i18n(self) -> None:
        self.assertIn("Nagrilens", t("app_title", "en"))
        self.assertIn("नागरीलेंस", t("app_title", "hi"))
        cl = {
            "district": "Bhopal",
            "block_ward": "Berasia Block",
            "department": "PHED",
            "grievance_count": 45,
            "root_cause_type": "infrastructure_fault",
            "repeat_rate": 0.72,
            "reopen_rate": 0.40,
            "sla_breach_rate": 0.25,
            "top_terms": ["handpump", "cylinder"],
        }
        self.assertIn("Berasia Block", format_cluster_summary(cl, "en"))
        self.assertIn("बुनियादी ढांचा खराबी", format_cluster_summary(cl, "hi"))

    def test_excel_export_bytes(self) -> None:
        df = pd.DataFrame([{"district": "Bhopal", "priority_score": 82.5}])
        raw = dataframe_to_excel_bytes(df, sheet_name="Hotspots")
        wb = openpyxl.load_workbook(io.BytesIO(raw))
        self.assertIn("Hotspots", wb.sheetnames)
        ws = wb["Hotspots"]
        self.assertEqual(ws["A2"].value, "Bhopal")


class TestExtendedAPIEndpoints(unittest.TestCase):
    """Verify additive API endpoints for timeseries map, hotspots, forecast, DiD impact, and governance."""

    def test_new_endpoints_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_url = f"sqlite:///{(Path(tmpdir) / 'upgrade_test.db').as_posix()}"
            run_full_pipeline(
                total_count=600,
                use_fast_embeddings=True,
                database_url=db_url,
                write_summary=False,
            )
            eng = build_engine(db_url)
            try:
                api_routes._SessionFactory = create_session_factory(eng)
                with TestClient(create_app(initialize_default_db=False)) as client:
                    ov = client.get("/api/overview").json()
                    self.assertIn("deltas", ov)
                    self.assertIn("avg_close_days", ov)

                    ts = client.get("/api/geospatial/timeseries?granularity=month")
                    self.assertEqual(ts.status_code, 200)
                    self.assertGreater(len(ts.json()), 0)
                    self.assertIn("top_issue", ts.json()[0])

                    hs = client.get("/api/hotspots")
                    self.assertEqual(hs.status_code, 200)
                    self.assertGreater(len(hs.json()), 0)
                    self.assertIn("priority_score", hs.json()[0])

                    fc = client.get("/api/forecast")
                    self.assertEqual(fc.status_code, 200)
                    self.assertIn("predicted_repeat_complaints_next_4w", fc.json()[0])

                    rq = client.get("/api/resolution-quality?repeat_window_days=7")
                    self.assertEqual(rq.status_code, 200)
                    self.assertEqual(rq.json()["repeat_window_days"], 7)

                    gov = client.get("/api/governance/stats")
                    self.assertEqual(gov.status_code, 200)
                    self.assertTrue(gov.json()["shadow_mode"])
                    self.assertIn("phone", gov.json()["pii_redacted_totals"])

                    ivs = client.get("/api/interventions").json()
                    if ivs:
                        iv_id = ivs[0]["id"]
                        fb = client.post(
                            f"/api/interventions/{iv_id}/feedback",
                            json={
                                "officer_decision": "accepted",
                                "action_status": "closed",
                                "action_owner": "PHED Block Nodal Officer",
                                "after_repeat_rate": 0.14,
                            },
                        )
                        self.assertEqual(fb.status_code, 200)
                        self.assertEqual(fb.json()["action_owner"], "PHED Block Nodal Officer")

                        imp = client.get(f"/api/impact/{iv_id}")
                        self.assertEqual(imp.status_code, 200)
                        self.assertIn("did_effect_pp", imp.json())
            finally:
                api_routes._SessionFactory = None
                eng.dispose()


if __name__ == "__main__":
    unittest.main()
