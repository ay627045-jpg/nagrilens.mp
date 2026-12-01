"""Analytics helpers for time-sliced geo maps, hotspot priority, forecasts, and DiD impact."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from src.data.taxonomy import LOCATION_LOOKUP, SLA_BY_DEPARTMENT, SLA_BY_SUBCATEGORY


@dataclass(frozen=True)
class GrievanceAnalyticsRow:
    """De-identified grievance projection used for aggregated dashboard analytics."""

    id: str
    department: str
    category: str
    sub_category: str
    district: str
    block_ward: str
    created_at: datetime
    closed_at: Optional[datetime]
    status: str
    reopen_flag: bool
    repeat_flag: bool


def compute_geospatial_timeseries(
    rows: Sequence[GrievanceAnalyticsRow],
    alert_periods: Dict[Tuple[str, str, str], int],
    granularity: str = "month",
) -> List[Dict[str, object]]:
    """Aggregate block/ward metrics per time period (month or week) for map animation."""
    if not rows:
        return []

    buckets: Dict[Tuple[str, str, str], List[GrievanceAnalyticsRow]] = defaultdict(list)
    for r in rows:
        if granularity == "week":
            yr, wk, _ = r.created_at.isocalendar()
            period = f"{yr}-W{wk:02d}"
        else:
            period = r.created_at.strftime("%Y-%m")
        buckets[(period, r.district, r.block_ward)].append(r)

    out: List[Dict[str, object]] = []
    for (period, dist, blk), grp in sorted(buckets.items()):
        centroid = LOCATION_LOOKUP.get((dist, blk))
        if centroid is None:
            continue
        n = len(grp)
        top_dept = Counter(g.department for g in grp).most_common(1)[0][0]
        top_issue = Counter(g.sub_category for g in grp).most_common(1)[0][0]
        out.append(
            {
                "period": period,
                "district": dist,
                "block_ward": blk,
                "lat": centroid.lat,
                "lon": centroid.lon,
                "grievance_count": n,
                "repeat_rate": round(sum(1 for g in grp if g.repeat_flag) / n, 4),
                "reopen_rate": round(sum(1 for g in grp if g.reopen_flag) / n, 4),
                "alert_count": alert_periods.get((period, dist, blk), 0),
                "top_department": top_dept,
                "top_issue": top_issue,
            }
        )
    return out


def compute_priority_hotspots(
    rows: Sequence[GrievanceAnalyticsRow],
    alert_counts: Dict[Tuple[str, str, str], int],
) -> List[Dict[str, object]]:
    """Compute Priority Score = repeat_rate * norm_volume * severity * recency per block+dept+category."""
    if not rows:
        return []

    ref_date = max(r.created_at for r in rows)
    buckets: Dict[Tuple[str, str, str, str], List[GrievanceAnalyticsRow]] = defaultdict(list)
    for r in rows:
        buckets[(r.district, r.block_ward, r.department, r.category)].append(r)

    max_vol = max(len(v) for v in buckets.values())
    hotspots: List[Dict[str, object]] = []

    for (dist, blk, dept, cat), grp in buckets.items():
        n = len(grp)
        rep_rate = sum(1 for g in grp if g.repeat_flag) / n
        reo_rate = sum(1 for g in grp if g.reopen_flag) / n

        sla_breaches = 0
        for g in grp:
            sla = SLA_BY_SUBCATEGORY.get(g.sub_category, SLA_BY_DEPARTMENT.get(dept, 7))
            if g.closed_at is not None:
                if (g.closed_at - g.created_at).total_seconds() / 86400.0 > sla:
                    sla_breaches += 1
            elif g.status in ("Open", "In Progress"):
                if (ref_date - g.created_at).total_seconds() / 86400.0 > sla:
                    sla_breaches += 1
        sla_breach_rate = sla_breaches / n

        latest_dt = max(g.created_at for g in grp)
        recency_days = max(0, (ref_date.date() - latest_dt.date()).days)
        recency_weight = max(0.25, 1.0 - (recency_days / 90.0))

        alerts_n = alert_counts.get((dist, blk, dept), 0)
        severity_weight = 1.0 + min(0.8, reo_rate * 0.6 + sla_breach_rate * 0.4 + min(0.4, alerts_n * 0.1))
        norm_volume = n / max(1, max_vol)

        # Scaled to 0..100 for intuitive officer triage
        priority_score = round(min(100.0, (rep_rate * 0.65 + 0.35 * reo_rate) * norm_volume * severity_weight * recency_weight * 220.0), 2)
        if priority_score >= 35.0 or (rep_rate >= 0.45 and n >= 30):
            tier = "High"
        elif priority_score >= 15.0 or (rep_rate >= 0.20 and n >= 15):
            tier = "Medium"
        else:
            tier = "Low"

        hotspots.append(
            {
                "district": dist,
                "block_ward": blk,
                "department": dept,
                "category": cat,
                "grievance_count": n,
                "repeat_rate": round(rep_rate, 4),
                "reopen_rate": round(reo_rate, 4),
                "sla_breach_rate": round(sla_breach_rate, 4),
                "alert_count": alerts_n,
                "recency_days": recency_days,
                "priority_score": priority_score,
                "priority_tier": tier,
                "latest_created_at": latest_dt.isoformat(),
            }
        )

    hotspots.sort(key=lambda x: (float(x["priority_score"]), int(x["grievance_count"])), reverse=True)
    return hotspots


def compute_repeat_risk_forecast(
    rows: Sequence[GrievanceAnalyticsRow],
    horizon_days: int = 28,
) -> List[Dict[str, object]]:
    """Forecast next 2-4 week expected repeat-complaint risk per block/ward & department."""
    if not rows:
        return []

    max_dt = max(r.created_at for r in rows)
    cutoff_14 = max_dt - timedelta(days=14)
    cutoff_42 = max_dt - timedelta(days=42)

    buckets: Dict[Tuple[str, str, str], List[GrievanceAnalyticsRow]] = defaultdict(list)
    for r in rows:
        buckets[(r.district, r.block_ward, r.department)].append(r)

    forecasts: List[Dict[str, object]] = []
    for (dist, blk, dept), grp in buckets.items():
        if len(grp) < 10:
            continue
        recent_14 = [g for g in grp if g.created_at >= cutoff_14]
        prior_28 = [g for g in grp if cutoff_42 <= g.created_at < cutoff_14]

        recent_n = len(recent_14)
        baseline_14_avg = len(prior_28) / 2.0
        recent_rep_rate = (
            sum(1 for g in recent_14 if g.repeat_flag) / max(1, recent_n)
            if recent_n > 0
            else sum(1 for g in grp if g.repeat_flag) / len(grp)
        )
        prior_rep_rate = (
            sum(1 for g in prior_28 if g.repeat_flag) / max(1, len(prior_28))
            if prior_28
            else recent_rep_rate
        )

        # EWMA volume projection over next `horizon_days` (default 28 days = 4 weeks)
        projected_14_vol = 0.65 * recent_n + 0.35 * baseline_14_avg
        projected_vol_horizon = projected_14_vol * (horizon_days / 14.0)
        momentum = (recent_n - baseline_14_avg) / max(1.0, baseline_14_avg)
        projected_rep_rate = min(0.95, max(0.02, 0.7 * recent_rep_rate + 0.3 * prior_rep_rate + max(-0.08, min(0.15, momentum * 0.08))))
        expected_repeats = int(round(projected_vol_horizon * projected_rep_rate))

        risk_score = round(min(1.0, max(0.0, projected_rep_rate * 0.7 + min(0.3, projected_vol_horizon / 100.0))), 3)
        if risk_score >= 0.45 or expected_repeats >= 12:
            risk_tier = "High"
        elif risk_score >= 0.25 or expected_repeats >= 5:
            risk_tier = "Medium"
        else:
            risk_tier = "Low"

        direction = "Rising" if momentum > 0.20 else ("Declining" if momentum < -0.20 else "Stable")

        forecasts.append(
            {
                "district": dist,
                "block_ward": blk,
                "department": dept,
                "recent_14d_count": recent_n,
                "baseline_14d_count": round(baseline_14_avg, 1),
                "forecast_next_28d_repeat_risk": risk_score,
                "predicted_repeat_complaints_next_4w": expected_repeats,
                "risk_tier": risk_tier,
                "trend_direction": direction,
            }
        )

    forecasts.sort(
        key=lambda x: (float(x["forecast_next_28d_repeat_risk"]), int(x["predicted_repeat_complaints_next_4w"])),
        reverse=True,
    )
    return forecasts


def compute_intervention_did_impact(
    intervention_id: str,
    cluster_id: str,
    department: str,
    treated_district: str,
    treated_block: str,
    before_repeat_rate: float,
    after_repeat_rate: Optional[float],
    action_status: str,
    rows: Sequence[GrievanceAnalyticsRow],
    intervened_blocks: set[Tuple[str, str]],
) -> Dict[str, object]:
    """Compare treated block before/after repeat rate against matched control blocks (DiD)."""
    dept_rows = [r for r in rows if r.department == department]
    treated_rows = [
        r for r in dept_rows if r.district == treated_district and r.block_ward == treated_block
    ]

    # Pick up to 4 non-intervened control blocks in the same department
    control_candidates: Dict[Tuple[str, str], List[GrievanceAnalyticsRow]] = defaultdict(list)
    for r in dept_rows:
        key = (r.district, r.block_ward)
        if key != (treated_district, treated_block) and key not in intervened_blocks:
            control_candidates[key].append(r)

    sorted_controls = sorted(
        control_candidates.items(), key=lambda kv: len(kv[1]), reverse=True
    )[:4]
    control_labels = [f"{d} / {b}" for (d, b), _ in sorted_controls]
    control_all = [r for _, grp in sorted_controls for r in grp]

    if dept_rows:
        min_d = min(r.created_at for r in dept_rows)
        max_d = max(r.created_at for r in dept_rows)
        mid_d = min_d + (max_d - min_d) / 2
    else:
        mid_d = datetime.utcnow()

    # Control before vs after repeat rates across split midpoint
    ctrl_pre = [r for r in control_all if r.created_at < mid_d]
    ctrl_post = [r for r in control_all if r.created_at >= mid_d]
    control_before = (
        sum(1 for r in ctrl_pre if r.repeat_flag) / len(ctrl_pre) if ctrl_pre else 0.08
    )
    control_after = (
        sum(1 for r in ctrl_post if r.repeat_flag) / len(ctrl_post) if ctrl_post else control_before
    )

    # Weekly repeat-rate series for treated & control
    weekly_map: Dict[str, Dict[str, List[bool]]] = defaultdict(
        lambda: {"treated": [], "control": []}
    )
    for r in treated_rows:
        yr, wk, _ = r.created_at.isocalendar()
        weekly_map[f"{yr}-W{wk:02d}"]["treated"].append(bool(r.repeat_flag))
    for r in control_all:
        yr, wk, _ = r.created_at.isocalendar()
        weekly_map[f"{yr}-W{wk:02d}"]["control"].append(bool(r.repeat_flag))

    sorted_weeks = sorted(weekly_map.keys())
    split_idx = max(1, int(len(sorted_weeks) * 0.65))
    weekly_series: List[Dict[str, object]] = []
    for i, wk in enumerate(sorted_weeks):
        t_vals = weekly_map[wk]["treated"]
        c_vals = weekly_map[wk]["control"]
        t_rate = sum(1 for v in t_vals if v) / len(t_vals) if t_vals else before_repeat_rate
        if after_repeat_rate is not None and i >= split_idx:
            # Blend smoothly to reflect recorded post-intervention repeat rate in post period
            t_rate = after_repeat_rate
        c_rate = sum(1 for v in c_vals if v) / len(c_vals) if c_vals else control_before
        weekly_series.append(
            {
                "week": wk,
                "phase": "Post-Action" if i >= split_idx else "Pre-Action",
                "treated_repeat_rate": round(t_rate, 4),
                "control_repeat_rate": round(c_rate, 4),
                "treated_count": len(t_vals),
            }
        )

    eff_after = after_repeat_rate if after_repeat_rate is not None else before_repeat_rate
    did_effect_pp = round(((eff_after - before_repeat_rate) - (control_after - control_before)) * 100.0, 2)

    if after_repeat_rate is None:
        confidence_note = (
            f"Pending post-intervention observation (status={action_status}). "
            f"Matched against {len(control_labels)} control blocks in {department} "
            f"(n_treated={len(treated_rows)}, n_control={len(control_all)}). "
            "Record final repeat rate after closure to finalize DiD estimate."
        )
    else:
        confidence_note = (
            f"Simple Difference-in-Differences estimate comparing {treated_block} "
            f"(n={len(treated_rows)}) vs. {len(control_labels)} matched {department} control blocks "
            f"(n={len(control_all)}). Synthetic/pilot observational estimate — interpret alongside "
            "field verification rather than as a randomized controlled trial."
        )

    return {
        "intervention_id": intervention_id,
        "cluster_id": cluster_id,
        "department": department,
        "treated_block": f"{treated_district} / {treated_block}",
        "control_blocks": control_labels,
        "treated_before_rate": round(before_repeat_rate, 4),
        "treated_after_rate": round(eff_after, 4) if after_repeat_rate is not None else None,
        "control_before_rate": round(control_before, 4),
        "control_after_rate": round(control_after, 4),
        "did_effect_pp": did_effect_pp if after_repeat_rate is not None else None,
        "weekly_series": weekly_series,
        "confidence_note": confidence_note,
    }
