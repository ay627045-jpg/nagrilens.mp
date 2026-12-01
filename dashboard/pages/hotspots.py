"""Hotspots & Priority Score page with multi-filtering and CSV/Excel export."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from dashboard.components.theme import (
    dataframe_to_excel_bytes,
    priority_badge_html,
    render_empty_state,
    render_guardrail_headers,
)
from dashboard.pages import get_context
from dashboard.services.api_client import fetch_hotspots
from dashboard.services.i18n import t


def render_hotspots_page() -> None:
    """Render filterable hotspot table with Priority Score and CSV/Excel downloads."""
    ctx = get_context()
    render_guardrail_headers(lang=ctx.lang, role_label=ctx.role)
    st.subheader(t("nav_hotspots", ctx.lang))
    st.caption(
        "Priority Score = repeat_rate × normalized_volume × severity_weight × recency_weight (0–100). "
        "Aggregated block/ward & category level only."
    )

    with st.spinner("Computing hotspot priority scores..."):
        rows = fetch_hotspots(
            department=ctx.effective_department,
            district=ctx.effective_district,
            category=ctx.search.category,
        )

    if not rows:
        render_empty_state(t("no_data", ctx.lang))
        return

    df = pd.DataFrame(rows)
    df["latest_date"] = pd.to_datetime(df["latest_created_at"]).dt.date

    c1, c2, c3, c4 = st.columns(4)
    dists = ["All"] + sorted(df["district"].unique().tolist())
    depts = ["All"] + sorted(df["department"].unique().tolist())
    cats = ["All"] + sorted(df["category"].unique().tolist())

    sel_dist = c1.selectbox("District", dists, key="hs_dist")
    sel_dept = c2.selectbox("Department", depts, key="hs_dept")
    sel_cat = c3.selectbox("Category", cats, key="hs_cat")

    min_d = df["latest_date"].min()
    max_d = df["latest_date"].max()
    date_range = c4.date_input(
        "Latest Activity Range",
        value=(min_d, max_d),
        min_value=min_d,
        max_value=max_d,
        key="hs_date_range",
    )

    filtered = df.copy()
    if sel_dist != "All":
        filtered = filtered[filtered["district"] == sel_dist]
    if sel_dept != "All":
        filtered = filtered[filtered["department"] == sel_dept]
    if sel_cat != "All":
        filtered = filtered[filtered["category"] == sel_cat]
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_d, end_d = date_range
        filtered = filtered[(filtered["latest_date"] >= start_d) & (filtered["latest_date"] <= end_d)]

    if filtered.empty:
        render_empty_state(t("no_data", ctx.lang))
        return

    # Summary badges
    hi_n = int((filtered["priority_tier"] == "High").sum())
    med_n = int((filtered["priority_tier"] == "Medium").sum())
    low_n = int((filtered["priority_tier"] == "Low").sum())
    st.markdown(
        f"{priority_badge_html('High')} <b>{hi_n}</b> &nbsp; "
        f"{priority_badge_html('Medium')} <b>{med_n}</b> &nbsp; "
        f"{priority_badge_html('Low')} <b>{low_n}</b>",
        unsafe_allow_html=True,
    )

    display_cols = [
        "priority_tier",
        "priority_score",
        "district",
        "block_ward",
        "department",
        "category",
        "grievance_count",
        "repeat_rate",
        "reopen_rate",
        "sla_breach_rate",
        "alert_count",
        "recency_days",
    ]
    out_df = filtered[display_cols].reset_index(drop=True)
    st.dataframe(out_df, use_container_width=True, height=440)

    e1, e2, _ = st.columns([1, 1, 3])
    e1.download_button(
        "Download CSV",
        data=out_df.to_csv(index=False).encode("utf-8"),
        file_name=f"nagrilens_hotspots_{date.today().isoformat()}.csv",
        mime="text/csv",
    )
    e2.download_button(
        "Download Excel (.xlsx)",
        data=dataframe_to_excel_bytes(out_df, sheet_name="PriorityHotspots"),
        file_name=f"nagrilens_hotspots_{date.today().isoformat()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


render_hotspots_page()
