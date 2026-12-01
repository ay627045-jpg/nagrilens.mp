"""Cached typed HTTP client communicating with the FastAPI backend."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import httpx
import streamlit as st


def get_api_base_url() -> str:
    """Return configured FastAPI base URL."""
    return os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def _clean_params(params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not params:
        return {}
    return {k: v for k, v in params.items() if v is not None and v != ""}


@st.cache_data(ttl=60, show_spinner=False)
def api_get(path: str, params_items: tuple[tuple[str, Any], ...] = ()) -> Any:
    """Perform a cached GET request against the FastAPI service."""
    params = dict(params_items)
    url = f"{get_api_base_url()}{path}"
    with httpx.Client(timeout=20.0) as client:
        resp = client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()


def fetch_overview(department: Optional[str] = None, district: Optional[str] = None) -> Dict[str, Any]:
    """Fetch overview KPIs and period-over-period deltas."""
    params = _clean_params({"department": department, "district": district})
    return api_get("/api/overview", tuple(sorted(params.items())))


def fetch_geospatial(department: Optional[str] = None, district: Optional[str] = None) -> List[Dict[str, Any]]:
    """Fetch aggregated block/ward metrics."""
    params = _clean_params({"department": department, "district": district})
    return api_get("/api/geospatial", tuple(sorted(params.items())))


def fetch_geospatial_timeseries(
    granularity: str = "month",
    department: Optional[str] = None,
    district: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch time-sliced block/ward metrics for the map slider."""
    params = _clean_params(
        {"granularity": granularity, "department": department, "district": district}
    )
    return api_get("/api/geospatial/timeseries", tuple(sorted(params.items())))


def fetch_hotspots(
    department: Optional[str] = None,
    district: Optional[str] = None,
    category: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch priority-scored hotspots."""
    params = _clean_params(
        {"department": department, "district": district, "category": category}
    )
    return api_get("/api/hotspots", tuple(sorted(params.items())))


def fetch_clusters(
    department: Optional[str] = None,
    district: Optional[str] = None,
    root_cause_type: Optional[str] = None,
    limit: int = 150,
) -> List[Dict[str, Any]]:
    """Fetch root-cause clusters."""
    params = _clean_params(
        {
            "department": department,
            "district": district,
            "root_cause_type": root_cause_type,
            "limit": limit,
        }
    )
    return api_get("/api/clusters", tuple(sorted(params.items())))


def fetch_cluster_detail(cluster_id: str) -> Dict[str, Any]:
    """Fetch drill-down details for a single cluster."""
    return api_get(f"/api/clusters/{cluster_id}")


def fetch_threads(
    department: Optional[str] = None,
    district: Optional[str] = None,
    limit: int = 40,
) -> List[Dict[str, Any]]:
    """Fetch recurring near-duplicate issue threads."""
    params = _clean_params({"department": department, "district": district, "limit": limit})
    return api_get("/api/threads", tuple(sorted(params.items())))


def fetch_alerts(
    severity: Optional[str] = None,
    department: Optional[str] = None,
    district: Optional[str] = None,
    limit: int = 150,
) -> List[Dict[str, Any]]:
    """Fetch emerging-issue anomaly alerts."""
    params = _clean_params(
        {"severity": severity, "department": department, "district": district, "limit": limit}
    )
    return api_get("/api/alerts", tuple(sorted(params.items())))


def fetch_forecast(
    department: Optional[str] = None,
    district: Optional[str] = None,
    limit: int = 60,
) -> List[Dict[str, Any]]:
    """Fetch 2-4 week expected repeat-risk forecasts."""
    params = _clean_params({"department": department, "district": district, "limit": limit})
    return api_get("/api/forecast", tuple(sorted(params.items())))


def fetch_resolution_quality(
    repeat_window_days: int = 14,
    department: Optional[str] = None,
    district: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch resolution-quality metrics for configurable N-day repeat window."""
    params = _clean_params(
        {
            "repeat_window_days": repeat_window_days,
            "department": department,
            "district": district,
        }
    )
    return api_get("/api/resolution-quality", tuple(sorted(params.items())))


def fetch_interventions(
    decision: Optional[str] = None,
    department: Optional[str] = None,
    district: Optional[str] = None,
    limit: int = 150,
) -> List[Dict[str, Any]]:
    """Fetch preventive intervention recommendations."""
    params = _clean_params(
        {"decision": decision, "department": department, "district": district, "limit": limit}
    )
    return api_get("/api/interventions", tuple(sorted(params.items())))


def fetch_impact(intervention_id: str) -> Dict[str, Any]:
    """Fetch before/after & Difference-in-Differences impact for an intervention."""
    return api_get(f"/api/impact/{intervention_id}")


def fetch_governance_stats() -> Dict[str, Any]:
    """Fetch PII redaction counts and governance stats."""
    return api_get("/api/governance/stats")


def fetch_audit_logs(limit: int = 50) -> List[Dict[str, Any]]:
    """Fetch shadow-mode audit log entries."""
    return api_get("/api/audit-logs", (("limit", limit),))


def post_officer_feedback(intervention_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Submit officer feedback and invalidate cached queries."""
    url = f"{get_api_base_url()}/api/interventions/{intervention_id}/feedback"
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()
    st.cache_data.clear()
    return data
