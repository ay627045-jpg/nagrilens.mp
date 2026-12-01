"""Trend monitoring and emerging-issue anomaly alerts with time-to-detect tracking."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import sqrt
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from src.data.taxonomy import PLANTED_PATTERNS


@dataclass(frozen=True)
class AlertInputItem:
    """Minimal de-identified record for daily anomaly detection."""

    id: str
    department: str
    district: str
    block_ward: str
    created_at: datetime
    cluster_id: Optional[str]
    planted_pattern_id: Optional[str]


@dataclass(frozen=True)
class DetectedAlert:
    """Emerging-issue anomaly alert triggered over rolling baseline."""

    alert_id: str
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
    planted_pattern_id: Optional[str]


def detect_emerging_alerts(
    items: Sequence[AlertInputItem],
    baseline_days: int = 14,
    z_threshold: float = 3.0,
    min_observed_count: int = 4,
    cooldown_days: int = 14,
) -> List[DetectedAlert]:
    """Detect emerging complaint spikes per (department, district, block_ward)."""
    if not items:
        return []

    min_date = min(it.created_at for it in items).date()
    max_date = max(it.created_at for it in items).date()
    num_days = (max_date - min_date).days + 1
    if num_days <= baseline_days:
        return []

    series: Dict[Tuple[str, str, str], np.ndarray] = defaultdict(
        lambda: np.zeros(num_days, dtype=np.int32)
    )
    meta_clusters: Dict[Tuple[str, str, str, int], List[Optional[str]]] = defaultdict(list)
    meta_planted: Dict[Tuple[str, str, str, int], List[Optional[str]]] = defaultdict(list)

    for it in items:
        day_idx = (it.created_at.date() - min_date).days
        key = (it.department, it.district, it.block_ward)
        series[key][day_idx] += 1
        if it.cluster_id:
            meta_clusters[(it.department, it.district, it.block_ward, day_idx)].append(
                it.cluster_id
            )
        if it.planted_pattern_id:
            meta_planted[(it.department, it.district, it.block_ward, day_idx)].append(
                it.planted_pattern_id
            )

    alerts: List[DetectedAlert] = []
    seq = 1

    for key, counts in sorted(series.items()):
        dept, dist, blk = key
        last_alert_day = -cooldown_days - 1

        for t in range(baseline_days, num_days):
            if t - last_alert_day < cooldown_days:
                continue

            # 3-day rolling observed count vs 14-day preceding baseline per 3-day equivalent
            win = counts[t - baseline_days : t]
            baseline_daily = float(np.mean(win))
            obs_3d = int(counts[max(0, t - 2) : t + 1].sum())
            expected_3d = max(0.6, baseline_daily * 3.0)
            std_3d = max(1.1, sqrt(expected_3d), float(np.std(win)) * sqrt(3.0))
            z = (obs_3d - expected_3d) / std_3d

            if obs_3d >= min_observed_count and z >= z_threshold:
                severity = "critical" if z >= 5.0 else ("high" if z >= 3.8 else "medium")
                alert_dt = datetime.combine(
                    min_date + timedelta(days=t), datetime.min.time(), tzinfo=items[0].created_at.tzinfo
                )

                # Attach dominant cluster / planted tag around trigger window
                cl_candidates: List[str] = []
                pat_candidates: List[str] = []
                for d in range(max(0, t - 2), t + 1):
                    cl_candidates.extend(c for c in meta_clusters.get((dept, dist, blk, d), []) if c)
                    pat_candidates.extend(p for p in meta_planted.get((dept, dist, blk, d), []) if p)

                cluster_id = cl_candidates[0] if cl_candidates else None
                planted_id = pat_candidates[0] if pat_candidates else None

                alerts.append(
                    DetectedAlert(
                        alert_id=f"ALT-{seq:05d}",
                        department=dept,
                        district=dist,
                        block_ward=blk,
                        alert_date=alert_dt,
                        baseline_count=round(expected_3d, 2),
                        observed_count=obs_3d,
                        z_score=round(float(z), 2),
                        severity=severity,
                        summary=(
                            f"3-day complaint volume ({obs_3d}) in {blk}, {dist} ({dept}) "
                            f"exceeded rolling baseline ({expected_3d:.1f}) with z={z:.2f}."
                        ),
                        cluster_id=cluster_id,
                        planted_pattern_id=planted_id,
                    )
                )
                seq += 1
                last_alert_day = t

    return alerts


def compute_time_to_detect_on_planted(
    alerts: Sequence[DetectedAlert],
    base_start_date: datetime,
) -> Dict[str, Optional[int]]:
    """Compute days from planted pattern onset to first matching alert."""
    results: Dict[str, Optional[int]] = {}
    for pat in PLANTED_PATTERNS:
        onset_dt = (base_start_date + timedelta(days=pat.start_day)).date()
        end_dt = (base_start_date + timedelta(days=pat.end_day)).date()
        matching = [
            a
            for a in alerts
            if a.district == pat.district
            and a.block_ward == pat.block_ward
            and a.department == pat.department
            and onset_dt <= a.alert_date.date() <= end_dt
        ]
        if not matching:
            results[pat.pattern_id] = None
        else:
            first_alert = min(a.alert_date.date() for a in matching)
            results[pat.pattern_id] = max(0, (first_alert - onset_dt).days)
    return results
