"""Export de-identified aggregated intelligence snapshot for the Vercel web deployment."""

from __future__ import annotations

import json
import math
import shutil
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import select

from scripts.evaluate import evaluate_and_write_report
from src.api.routes import (
    _load_analytics_rows,
    get_governance_stats,
    get_overview,
    get_resolution_quality,
    list_alerts,
    list_audit_logs,
    list_clusters,
    list_interventions,
    list_threads,
)
from src.db.models import Grievance
from src.db.session import build_engine, create_session_factory
from src.governance.guardrails import assert_no_individual_pii_exposure
from src.intelligence.analytics import (
    compute_geospatial_timeseries,
    compute_intervention_did_impact,
    compute_priority_hotspots,
    compute_repeat_risk_forecast,
)
from src.api.routes import get_geospatial
from collections import Counter


def export_snapshot() -> Path:
    """Export all aggregated, PII-free dashboard views to public/data/snapshot.json."""
    web_data_dir = ROOT_DIR / "public" / "data"
    web_data_dir.mkdir(parents=True, exist_ok=True)

    # Copy vendored MP district boundaries GeoJSON
    src_geo = ROOT_DIR / "dashboard" / "assets" / "mp_districts.geojson"
    shutil.copy2(src_geo, web_data_dir / "mp_districts.geojson")

    engine = build_engine()
    SessionLocal = create_session_factory(engine)
    with SessionLocal() as db:
        overview = get_overview(department=None, district=None, db=db).model_dump(mode="json")
        geospatial = [g.model_dump(mode="json") for g in get_geospatial(department=None, district=None, db=db)]

        g_rows = _load_analytics_rows(db)
        clusters_raw = list_clusters(department=None, district=None, root_cause_type=None, limit=150, db=db)
        alerts = [a.model_dump(mode="json") for a in list_alerts(severity=None, department=None, district=None, limit=200, db=db)]
        interventions = [iv.model_dump(mode="json") for iv in list_interventions(decision=None, department=None, district=None, limit=150, db=db)]
        threads = list_threads(department=None, district=None, limit=40, db=db)
        governance_stats = get_governance_stats(db=db).model_dump(mode="json")
        audit_logs = [lg.model_dump(mode="json") for lg in list_audit_logs(limit=100, db=db)]

        # Precompute weekly trends per cluster
        cluster_g_rows = db.execute(
            select(Grievance.cluster_id, Grievance.created_at, Grievance.repeat_flag).where(
                Grievance.cluster_id.is_not(None)
            )
        ).all()
        wk_map: Dict[str, Dict[str, List[bool]]] = defaultdict(lambda: defaultdict(list))
        for cid, dt, rep in cluster_g_rows:
            yr, wk, _ = dt.isocalendar()
            wk_map[str(cid)][f"{yr}-W{wk:02d}"].append(bool(rep))

        clusters: List[Dict[str, Any]] = []
        for cl in clusters_raw:
            d = cl.model_dump(mode="json")
            for txt in d.get("example_redacted_texts", []):
                assert_no_individual_pii_exposure(txt)
            d["weekly_trend"] = [
                {
                    "week_start": wk,
                    "count": len(flags),
                    "repeat_count": sum(1 for f in flags if f),
                }
                for wk, flags in sorted(wk_map.get(d["id"], {}).items())
            ]
            clusters.append(d)

        # Monthly geo timeseries for map slider
        al_period_counts: Counter[tuple[str, str, str]] = Counter()
        for a in alerts:
            period = str(a["alert_date"])[:7]
            al_period_counts[(period, a["district"], a["block_ward"])] += 1
        geo_timeseries = compute_geospatial_timeseries(g_rows, al_period_counts, granularity="month")

        al_dept_counts: Counter[tuple[str, str, str]] = Counter(
            (a["district"], a["block_ward"], a["department"]) for a in alerts
        )
        hotspots = compute_priority_hotspots(g_rows, al_dept_counts)[:300]
        forecast = compute_repeat_risk_forecast(g_rows)[:80]

        # Precompute DiD impact for all interventions
        intervened_blocks = {(iv["district"], iv["block_ward"]) for iv in interventions}
        impacts: Dict[str, Any] = {}
        for iv in interventions:
            impacts[iv["id"]] = compute_intervention_did_impact(
                intervention_id=iv["id"],
                cluster_id=iv["cluster_id"],
                department=iv["department"],
                treated_district=iv["district"],
                treated_block=iv["block_ward"],
                before_repeat_rate=iv["before_repeat_rate"],
                after_repeat_rate=iv["after_repeat_rate"],
                action_status=iv["action_status"],
                rows=g_rows,
                intervened_blocks=intervened_blocks,
            )

        rq_windows = {
            str(w): get_resolution_quality(repeat_window_days=w, department=None, district=None, db=db)
            for w in (7, 14, 30)
        }

        # Deterministic synthetic population (lakhs) per MP district for complaints-per-lakh rate
        synthetic_pop_lakh: Dict[str, float] = {
            "Indore": 32.8,
            "Bhopal": 23.7,
            "Jabalpur": 24.6,
            "Gwalior": 20.3,
            "Ujjain": 19.9,
            "Sagar": 23.8,
            "Rewa": 23.7,
            "Satna": 22.3,
            "Chhindwara": 20.9,
            "Morena": 19.7,
            "Betul": 15.8,
            "Dewas": 15.6,
            "Ratlam": 14.5,
            "Vidisha": 14.6,
            "Sehore": 13.1,
            "Khandwa": 13.1,
            "Damoh": 12.6,
            "Shahdol": 10.7,
        }

        # Enrich geospatial points with priority_score (0-100), severity_tier, avg_close_days, top_issues, trend
        max_dt = max((r.created_at for r in g_rows), default=None)
        block_groups: Dict[tuple[str, str], List[Any]] = defaultdict(list)
        dist_groups: Dict[str, List[Any]] = defaultdict(list)
        month_groups: Dict[str, List[Any]] = defaultdict(list)
        cat_groups: Dict[str, List[Any]] = defaultdict(list)

        for r in g_rows:
            block_groups[(r.district, r.block_ward)].append(r)
            dist_groups[r.district].append(r)
            month_groups[r.created_at.strftime("%Y-%m")].append(r)
            cat_groups[r.category].append(r)

        c30 = (max_dt - timedelta(days=30)) if max_dt else None
        c60 = (max_dt - timedelta(days=60)) if max_dt else None
        raw_scores: List[float] = []
        for g in geospatial:
            items = block_groups.get((g["district"], g["block_ward"]), [])
            cls_days = [
                max(0.0, (x.closed_at - x.created_at).total_seconds() / 86400.0)
                for x in items
                if x.closed_at is not None
            ]
            avg_cls = round(sum(cls_days) / len(cls_days), 1) if cls_days else 0.0
            top3 = [sub for sub, _ in Counter(x.sub_category for x in items).most_common(3)]
            recency_days = (
                max(0, (max_dt - max(x.created_at for x in items)).days)
                if items and max_dt
                else 30
            )
            if c30 and c60 and items:
                cur_n = sum(1 for x in items if x.created_at >= c30)
                prev_n = sum(1 for x in items if c60 <= x.created_at < c30)
                trend = "up" if cur_n > prev_n * 1.1 else ("down" if cur_n < prev_n * 0.9 else "flat")
            else:
                trend = "flat"
            recency_factor = 1.0 / (1.0 + recency_days / 7.0)
            raw_p = (
                float(g["repeat_rate"])
                * float(g["grievance_count"])
                * max(0.05, float(g["reopen_rate"]))
                * recency_factor
            )
            g["avg_close_days"] = avg_cls
            g["top_issues"] = top3
            g["trend"] = trend
            g["recency_days"] = recency_days
            g["_raw_priority"] = raw_p
            raw_scores.append(raw_p)

        max_raw_p = max(raw_scores) if raw_scores else 1.0
        for g in geospatial:
            raw_v = float(g.pop("_raw_priority", 0.0))
            g["priority_score"] = round((raw_v / max(1e-9, max_raw_p)) * 100.0, 1)

        ranked_geo = sorted(geospatial, key=lambda x: float(x["priority_score"]), reverse=True)
        n_geo = len(ranked_geo)
        crit_cutoff = max(1, math.ceil(n_geo * 0.05))
        high_cutoff = max(crit_cutoff + 1, math.ceil(n_geo * 0.25))
        med_cutoff = max(high_cutoff + 1, math.ceil(n_geo * 0.60))
        for idx, g in enumerate(ranked_geo):
            if idx < crit_cutoff:
                g["severity_tier"] = "Critical"
            elif idx < high_cutoff:
                g["severity_tier"] = "High"
            elif idx < med_cutoff:
                g["severity_tier"] = "Medium"
            else:
                g["severity_tier"] = "Low"

        dist_alerts: Counter[str] = Counter(str(a["district"]) for a in alerts)
        district_stats: List[Dict[str, Any]] = []
        for dist, d_items in sorted(dist_groups.items()):
            n_d = len(d_items)
            d_rep = round(sum(1 for x in d_items if x.repeat_flag) / n_d, 4)
            d_reo = round(sum(1 for x in d_items if x.reopen_flag) / n_d, 4)
            d_cls = [
                max(0.0, (x.closed_at - x.created_at).total_seconds() / 86400.0)
                for x in d_items
                if x.closed_at is not None
            ]
            d_avg_cls = round(sum(d_cls) / len(d_cls), 2) if d_cls else 0.0
            pop = synthetic_pop_lakh.get(dist, 15.0)
            district_stats.append(
                {
                    "district": dist,
                    "grievance_count": n_d,
                    "repeat_rate": d_rep,
                    "reopen_rate": d_reo,
                    "avg_close_days": d_avg_cls,
                    "synthetic_population_lakh": pop,
                    "complaints_per_lakh": round(n_d / pop, 1),
                    "alert_count": dist_alerts.get(dist, 0),
                }
            )
        district_stats.sort(key=lambda x: float(x["repeat_rate"]), reverse=True)

        monthly_trend = [
            {
                "month": m,
                "count": len(m_items),
                "repeat_count": sum(1 for x in m_items if x.repeat_flag),
                "repeat_rate": round(sum(1 for x in m_items if x.repeat_flag) / max(1, len(m_items)), 4),
            }
            for m, m_items in sorted(month_groups.items())
        ]
        total_g_n = max(1, len(g_rows))
        category_breakdown = sorted(
            [
                {
                    "category": cat,
                    "count": len(c_items),
                    "share_pct": round((len(c_items) / total_g_n) * 100.0, 1),
                    "repeat_rate": round(sum(1 for x in c_items if x.repeat_flag) / max(1, len(c_items)), 4),
                }
                for cat, c_items in cat_groups.items()
            ],
            key=lambda x: int(x["count"]),
            reverse=True,
        )
        statistics_summary = {
            "monthly_trend": monthly_trend,
            "category_breakdown": category_breakdown,
        }

    engine.dispose()

    eval_metrics = evaluate_and_write_report(seed_demo_feedback=False)

    snapshot = {
        "overview": overview,
        "evaluation": eval_metrics,
        "geospatial": geospatial,
        "geospatial_timeseries": geo_timeseries,
        "district_stats": district_stats,
        "statistics_summary": statistics_summary,
        "hotspots": hotspots,
        "clusters": clusters,
        "alerts": alerts,
        "forecast": forecast,
        "interventions": interventions,
        "impacts": impacts,
        "resolution_quality": rq_windows,
        "threads": threads,
        "governance": governance_stats,
        "audit_logs": audit_logs,
    }
    out_path = web_data_dir / "snapshot.json"
    out_path.write_text(json.dumps(snapshot, separators=(",", ":")), encoding="utf-8")
    print(f"Exported Vercel snapshot: {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")
    return out_path


if __name__ == "__main__":
    export_snapshot()
