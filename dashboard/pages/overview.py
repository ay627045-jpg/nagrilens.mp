"""Overview & MP Map page showing KPIs with deltas, locked MP map, and drill-down."""

from __future__ import annotations

import streamlit as st

from dashboard.components.map_view import render_mp_map
from dashboard.components.theme import render_empty_state, render_guardrail_headers
from dashboard.components.what_if import render_what_if_panel
from dashboard.pages import get_context
from dashboard.services.api_client import (
    fetch_clusters,
    fetch_geospatial,
    fetch_geospatial_timeseries,
    fetch_overview,
)
from dashboard.services.i18n import t


def render_overview_page() -> None:
    """Render KPI overview cards with period deltas and the interactive MP choropleth map."""
    ctx = get_context()
    role_desc = f"{ctx.role}" + (
        f": {ctx.effective_district or ctx.effective_department}"
        if (ctx.effective_district or ctx.effective_department)
        else ""
    )
    render_guardrail_headers(lang=ctx.lang, role_label=role_desc)
    st.subheader(t("nav_overview", ctx.lang))

    with st.spinner("Loading CM Helpline 181 intelligence..."):
        overview = fetch_overview(
            department=ctx.effective_department,
            district=ctx.effective_district,
        )
        geo_all = fetch_geospatial(
            department=ctx.effective_department,
            district=ctx.effective_district,
        )
        geo_ts = fetch_geospatial_timeseries(
            granularity="month"
            if st.session_state.get("mp_map_granularity", "month") != "week"
            else "week",
            department=ctx.effective_department,
            district=ctx.effective_district,
        )

    if overview["total_grievances"] == 0:
        render_empty_state(t("no_data", ctx.lang))
        return

    deltas = overview.get("deltas") or {}
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric(
        t("kpi_total", ctx.lang),
        f"{overview['total_grievances']:,}",
        delta=f"{deltas['grievances_pct']:+.1f}% vs 30d" if "grievances_pct" in deltas else None,
    )
    k2.metric(
        t("kpi_repeat", ctx.lang),
        f"{overview['overall_repeat_rate']:.1%}",
        delta=f"{deltas['repeat_rate_pp']:+.1f} pp" if "repeat_rate_pp" in deltas else None,
        delta_color="inverse",
    )
    k3.metric(
        t("kpi_reopen", ctx.lang),
        f"{overview['overall_reopen_rate']:.1%}",
        delta=f"{deltas['reopen_rate_pp']:+.1f} pp" if "reopen_rate_pp" in deltas else None,
        delta_color="inverse",
    )
    k4.metric(
        t("kpi_close_sla", ctx.lang),
        f"{overview['avg_close_days']:.1f}d / {overview['sla_target_days']:.0f}d",
        delta=f"{deltas['avg_close_diff']:+.1f}d" if "avg_close_diff" in deltas else None,
        delta_color="inverse",
    )
    k5.metric(
        t("kpi_alerts", ctx.lang),
        f"{overview['alerts_count']:,}",
        delta=f"{deltas['alerts_diff']:+.0f} vs 30d" if "alerts_diff" in deltas else None,
        delta_color="inverse",
    )
    k6.metric(
        t("kpi_closed_pct", ctx.lang),
        f"{overview['actions_closed_rate']:.0%}",
        delta=f"{overview['interventions_closed']}/{overview['interventions_accepted']} closed"
        if overview["interventions_accepted"]
        else "0 accepted",
    )

    st.markdown("---")
    render_mp_map(
        geo_overall=geo_all,
        geo_timeseries=geo_ts,
        lang=ctx.lang,
        selected_district_filter=ctx.effective_district,
    )

    st.markdown("---")
    clusters = fetch_clusters(
        department=ctx.effective_department,
        district=ctx.effective_district,
        root_cause_type=ctx.search.root_cause_type,
        limit=40,
    )
    render_what_if_panel(clusters, lang=ctx.lang)


render_overview_page()
