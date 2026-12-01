"""Resolution-quality signals: reopen rate, SLA comparison, and closed-but-repeated within N days."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from src.data.taxonomy import SLA_BY_DEPARTMENT, SLA_BY_SUBCATEGORY


@dataclass(frozen=True)
class QualityInputItem:
    """Minimal de-identified grievance record for resolution-quality calculation."""

    id: str
    department: str
    district: str
    block_ward: str
    sub_category: str
    created_at: datetime
    closed_at: Optional[datetime]
    status: str
    reopen_flag: bool
    repeat_flag: bool


@dataclass(frozen=True)
class QualityBreakdown:
    """Aggregated resolution-quality signals for a department or block/ward."""

    group_key: str
    total_count: int
    closed_count: int
    reopen_rate: float
    repeat_rate: float
    median_close_days: float
    p90_close_days: float
    sla_target_days: float
    sla_breach_rate: float
    closed_repeated_within_n_days_rate: float


def _compute_group_metrics(
    group_key: str,
    items: Sequence[QualityInputItem],
    repeat_window_days: int,
    sla_override: Optional[float] = None,
) -> QualityBreakdown:
    n = len(items)
    if n == 0:
        return QualityBreakdown(
            group_key=group_key,
            total_count=0,
            closed_count=0,
            reopen_rate=0.0,
            repeat_rate=0.0,
            median_close_days=0.0,
            p90_close_days=0.0,
            sla_target_days=0.0,
            sla_breach_rate=0.0,
            closed_repeated_within_n_days_rate=0.0,
        )

    close_durations: List[float] = []
    sla_targets: List[int] = []
    sla_breaches = 0
    closed_count = 0
    closed_repeated = 0
    window_sec = float(repeat_window_days * 86400)

    # Index arrival timestamps by (dept, district, block_ward, sub_category) for O(log k) / fast scan
    by_loc_sub: Dict[Tuple[str, str, str, str], List[float]] = defaultdict(list)
    for it in items:
        by_loc_sub[(it.department, it.district, it.block_ward, it.sub_category)].append(
            it.created_at.timestamp()
        )
    for key in by_loc_sub:
        by_loc_sub[key].sort()

    latest_ts = max(it.created_at.timestamp() for it in items)

    for it in items:
        sla = SLA_BY_SUBCATEGORY.get(it.sub_category, SLA_BY_DEPARTMENT.get(it.department, 7))
        sla_targets.append(sla)
        if it.closed_at is not None:
            closed_count += 1
            dur_days = max(0.0, (it.closed_at - it.created_at).total_seconds() / 86400.0)
            close_durations.append(dur_days)
            if dur_days > sla:
                sla_breaches += 1

            closed_ts = it.closed_at.timestamp()
            arrivals = by_loc_sub[(it.department, it.district, it.block_ward, it.sub_category)]
            has_followup = any(0 < (t - closed_ts) <= window_sec for t in arrivals)
            if has_followup and (it.repeat_flag or it.reopen_flag):
                closed_repeated += 1
        elif it.status in ("Open", "In Progress"):
            if (latest_ts - it.created_at.timestamp()) / 86400.0 > sla:
                sla_breaches += 1

    med_close = float(np.median(close_durations)) if close_durations else 0.0
    p90_close = float(np.percentile(close_durations, 90)) if close_durations else 0.0
    avg_sla = sla_override if sla_override is not None else float(np.mean(sla_targets))

    return QualityBreakdown(
        group_key=group_key,
        total_count=n,
        closed_count=closed_count,
        reopen_rate=round(sum(1 for it in items if it.reopen_flag) / n, 4),
        repeat_rate=round(sum(1 for it in items if it.repeat_flag) / n, 4),
        median_close_days=round(med_close, 2),
        p90_close_days=round(p90_close, 2),
        sla_target_days=round(avg_sla, 1),
        sla_breach_rate=round(sla_breaches / n, 4),
        closed_repeated_within_n_days_rate=round(closed_repeated / max(1, closed_count), 4),
    )


def compute_resolution_quality(
    items: Sequence[QualityInputItem],
    repeat_window_days: int = 14,
) -> Dict[str, object]:
    """Compute overall, per-department, and per-block resolution-quality metrics."""
    overall = _compute_group_metrics("ALL", items, repeat_window_days=repeat_window_days)

    by_dept: Dict[str, List[QualityInputItem]] = defaultdict(list)
    by_loc: Dict[Tuple[str, str], List[QualityInputItem]] = defaultdict(list)
    for it in items:
        by_dept[it.department].append(it)
        by_loc[(it.district, it.block_ward)].append(it)

    dept_metrics = [
        _compute_group_metrics(
            dept,
            grp,
            repeat_window_days=repeat_window_days,
            sla_override=float(SLA_BY_DEPARTMENT.get(dept, 7)),
        )
        for dept, grp in sorted(by_dept.items())
    ]

    loc_metrics = [
        _compute_group_metrics(f"{dist} :: {blk}", grp, repeat_window_days=repeat_window_days)
        for (dist, blk), grp in sorted(by_loc.items())
    ]

    return {
        "overall": overall,
        "by_department": dept_metrics,
        "by_location": loc_metrics,
        "repeat_window_days": repeat_window_days,
    }
