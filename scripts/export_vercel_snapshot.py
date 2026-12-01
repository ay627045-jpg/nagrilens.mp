"""Export de-identified aggregated intelligence snapshot for the Vercel web deployment."""

from __future__ import annotations

import json
import shutil
import sys
from collections import defaultdict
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

    engine.dispose()

    eval_metrics = evaluate_and_write_report(seed_demo_feedback=False)

    snapshot = {
        "overview": overview,
        "evaluation": eval_metrics,
        "geospatial": geospatial,
        "geospatial_timeseries": geo_timeseries,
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
