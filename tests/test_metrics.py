"""Unit tests for resolution-quality signals, emerging alerts, and recommendations."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from src.data.synthetic_generator import BASE_START_DATE
from src.intelligence.alerts import (
    AlertInputItem,
    compute_time_to_detect_on_planted,
    detect_emerging_alerts,
)
from src.intelligence.analytics import (
    GrievanceAnalyticsRow,
    compute_intervention_did_impact,
)
from src.intelligence.clustering import DetectedCluster
from src.intelligence.recommender import recommend_interventions
from src.intelligence.resolution_quality import QualityInputItem, compute_resolution_quality


class TestMetricsAndSignals(unittest.TestCase):
    """Verify reopen rate, SLA breach, closed-repeat-N-days, alert TTD, and recommender."""

    def test_resolution_quality_closed_repeat_within_n_days(self) -> None:
        base = datetime(2026, 9, 1, 10, 0, tzinfo=timezone.utc)
        items = [
            # Closed in 2 days (<= 7d SLA), followed by repeat 4 days after closure
            QualityInputItem(
                id="G1",
                department="PHED",
                district="Bhopal",
                block_ward="Berasia Block",
                sub_category="Handpump Repair",
                created_at=base,
                closed_at=base + timedelta(days=2),
                status="Closed",
                reopen_flag=False,
                repeat_flag=True,
            ),
            QualityInputItem(
                id="G2",
                department="PHED",
                district="Bhopal",
                block_ward="Berasia Block",
                sub_category="Handpump Repair",
                created_at=base + timedelta(days=6),
                closed_at=base + timedelta(days=18),  # 12 days > 7d SLA
                status="Reopened",
                reopen_flag=True,
                repeat_flag=True,
            ),
        ]
        res = compute_resolution_quality(items, repeat_window_days=14)
        overall = res["overall"]
        self.assertEqual(overall.total_count, 2)  # type: ignore[union-attr]
        self.assertEqual(overall.reopen_rate, 0.5)  # type: ignore[union-attr]
        self.assertEqual(overall.repeat_rate, 1.0)  # type: ignore[union-attr]
        self.assertEqual(overall.sla_breach_rate, 0.5)  # type: ignore[union-attr]
        self.assertEqual(overall.closed_repeated_within_n_days_rate, 0.5)  # type: ignore[union-attr]

    def test_emerging_alert_and_time_to_detect(self) -> None:
        items: list[AlertInputItem] = []
        # 20 quiet baseline days (0-1 complaints/day), then sharp spike on day 50 (PAT_HANDPUMP_BHOPAL)
        for d in range(20, 50):
            if d % 5 == 0:
                items.append(
                    AlertInputItem(
                        id=f"BG-{d}",
                        department="PHED",
                        district="Bhopal",
                        block_ward="Berasia Block",
                        created_at=BASE_START_DATE + timedelta(days=d),
                        cluster_id=None,
                        planted_pattern_id=None,
                    )
                )
        for d in range(50, 56):
            for k in range(5):
                items.append(
                    AlertInputItem(
                        id=f"SP-{d}-{k}",
                        department="PHED",
                        district="Bhopal",
                        block_ward="Berasia Block",
                        created_at=BASE_START_DATE + timedelta(days=d),
                        cluster_id="CLU-00001",
                        planted_pattern_id="PAT_HANDPUMP_BHOPAL",
                    )
                )
        alerts = detect_emerging_alerts(items, baseline_days=14, z_threshold=3.0)
        self.assertGreaterEqual(len(alerts), 1)
        ttd = compute_time_to_detect_on_planted(alerts, BASE_START_DATE)
        self.assertIsNotNone(ttd["PAT_HANDPUMP_BHOPAL"])
        self.assertLessEqual(ttd["PAT_HANDPUMP_BHOPAL"], 2)  # type: ignore[arg-type]

    def test_recommender_includes_explanation_confidence_and_human_review(self) -> None:
        cluster = DetectedCluster(
            cluster_id="CLU-00001",
            department="PHED",
            district="Bhopal",
            block_ward="Berasia Block",
            category="Drinking Water Supply",
            root_cause_type="infrastructure_fault",
            root_cause_confidence=0.88,
            root_cause_reasoning="High repeat handpump cylinder failure.",
            top_terms=("handpump", "cylinder", "berasia"),
            example_redacted_texts=("Berasia handpump broken again.",),
            grievance_ids=("G1", "G2"),
            grievance_count=45,
            repeat_rate=0.78,
            reopen_rate=0.40,
            sla_breach_rate=0.22,
            closed_repeat_n_days_rate=0.35,
            trend_slope=2.1,
            window_start=BASE_START_DATE,
            window_end=BASE_START_DATE + timedelta(days=30),
            planted_pattern_id="PAT_HANDPUMP_BHOPAL",
        )
        recs = recommend_interventions([cluster])
        self.assertEqual(len(recs), 1)
        self.assertTrue(recs[0].human_review_required)
        self.assertTrue(0.0 <= recs[0].confidence_score <= 1.0)
        self.assertIn("Berasia Block", recs[0].explanation)

    def test_did_impact_vs_control_wards(self) -> None:
        base = datetime(2026, 8, 1, 9, 0, tzinfo=timezone.utc)
        rows: list[GrievanceAnalyticsRow] = []
        # Treated block (Berasia Block): 20 records across 4 weeks
        for i in range(20):
            rows.append(
                GrievanceAnalyticsRow(
                    id=f"T-{i}",
                    department="PHED",
                    category="Drinking Water Supply",
                    sub_category="Handpump Repair",
                    district="Bhopal",
                    block_ward="Berasia Block",
                    created_at=base + timedelta(days=i),
                    closed_at=base + timedelta(days=i + 2),
                    status="Closed",
                    reopen_flag=False,
                    repeat_flag=(i < 10),
                )
            )
        # Control block (Phanda Block): steady ~20% repeat rate
        for i in range(20):
            rows.append(
                GrievanceAnalyticsRow(
                    id=f"C-{i}",
                    department="PHED",
                    category="Drinking Water Supply",
                    sub_category="Handpump Repair",
                    district="Bhopal",
                    block_ward="Phanda Block",
                    created_at=base + timedelta(days=i),
                    closed_at=base + timedelta(days=i + 3),
                    status="Closed",
                    reopen_flag=False,
                    repeat_flag=(i % 5 == 0),
                )
            )

        res = compute_intervention_did_impact(
            intervention_id="INT-1",
            cluster_id="CLU-1",
            department="PHED",
            treated_district="Bhopal",
            treated_block="Berasia Block",
            before_repeat_rate=0.60,
            after_repeat_rate=0.22,
            action_status="closed",
            rows=rows,
            intervened_blocks={("Bhopal", "Berasia Block")},
        )
        self.assertEqual(res["control_blocks"], ["Bhopal / Phanda Block"])
        self.assertLess(res["did_effect_pp"], 0)  # type: ignore[arg-type]
        self.assertGreaterEqual(len(res["weekly_series"]), 2)  # type: ignore[arg-type]

        pending = compute_intervention_did_impact(
            intervention_id="INT-2",
            cluster_id="CLU-2",
            department="PHED",
            treated_district="Bhopal",
            treated_block="Berasia Block",
            before_repeat_rate=0.60,
            after_repeat_rate=None,
            action_status="pending",
            rows=rows,
            intervened_blocks={("Bhopal", "Berasia Block")},
        )
        self.assertIsNone(pending["treated_after_rate"])
        self.assertIsNone(pending["did_effect_pp"])


if __name__ == "__main__":
    unittest.main()
