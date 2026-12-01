"""Resolution Quality page: Closed-but-repeated within N days, reopen analysis & dept ranking."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.theme import render_empty_state, render_guardrail_headers
from dashboard.pages import get_context
from dashboard.services.api_client import fetch_resolution_quality, fetch_threads
from dashboard.services.i18n import t


def render_resolution_quality_page() -> None:
    """Render resolution quality rankings, closed-repeat-N-days hotspots, and reopen breakdown."""
    ctx = get_context()
    render_guardrail_headers(lang=ctx.lang, role_label=ctx.role)
    st.subheader(t("nav_quality", ctx.lang))

    n_days = st.radio(
        "Closed-but-Repeated Window (N days)",
        options=[7, 14, 30],
        index=1,
        horizontal=True,
        key="rq_n_days",
    )

    with st.spinner("Computing SLA, reopen, and premature-closure signals..."):
        rq = fetch_resolution_quality(
            repeat_window_days=n_days,
            department=ctx.effective_department,
            district=ctx.effective_district,
        )
        threads = fetch_threads(
            department=ctx.effective_department,
            district=ctx.effective_district,
            limit=30,
        )

    dept_df = pd.DataFrame(rq["by_department"])
    if dept_df.empty:
        render_empty_state(t("no_data", ctx.lang))
        return

    # Rank departments by composite closure quality (lower reopen & SLA breach = better)
    dept_df["quality_rank_score"] = (
        (1.0 - dept_df["reopen_rate"]) * 0.35
        + (1.0 - dept_df["sla_breach_rate"]) * 0.35
        + (1.0 - dept_df["closed_repeated_within_n_days_rate"]) * 0.30
    ).round(3)
    dept_df = dept_df.sort_values("quality_rank_score", ascending=False).reset_index(drop=True)

    c1, c2 = st.columns(2)
    with c1:
        fig_sla = px.bar(
            dept_df,
            x="group_key",
            y=["median_close_days", "sla_target_days"],
            barmode="group",
            title="Median Time-to-Close vs. Department SLA Target (Days)",
            labels={"group_key": "Department", "value": "Days"},
            height=340,
        )
        fig_sla.update_layout(paper_bgcolor="#131A2A", plot_bgcolor="#131A2A", font=dict(color="#E5E7EB"))
        st.plotly_chart(fig_sla, use_container_width=True)

    with c2:
        cat_df = pd.DataFrame(rq.get("reopen_by_category", []))
        if not cat_df.empty:
            fig_reo = px.bar(
                cat_df.sort_values("reopen_rate", ascending=False),
                x="category",
                y="reopen_rate",
                title="Reopen Rate Analysis by Service Category",
                labels={"reopen_rate": "Reopen Rate", "category": "Category"},
                height=340,
            )
            fig_reo.update_yaxes(tickformat=".0%")
            fig_reo.update_layout(paper_bgcolor="#131A2A", plot_bgcolor="#131A2A", font=dict(color="#E5E7EB"))
            st.plotly_chart(fig_reo, use_container_width=True)

    st.markdown("### Department-Wise Closure Quality Ranking")
    st.dataframe(dept_df, use_container_width=True)

    st.markdown(f"### Top Blocks: Closed but Repeated Within {n_days} Days")
    loc_df = pd.DataFrame(rq["top_hotspot_locations"])
    if not loc_df.empty:
        st.dataframe(loc_df, use_container_width=True)

    if threads:
        st.markdown("### Top Linked Near-Duplicate Issue Threads")
        st.dataframe(pd.DataFrame(threads), use_container_width=True)


render_resolution_quality_page()
