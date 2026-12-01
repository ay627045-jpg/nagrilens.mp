"""Root-Cause Clusters page with explainable bilingual summaries and trend sparklines."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.theme import (
    priority_badge_html,
    render_empty_state,
    render_guardrail_headers,
)
from dashboard.pages import get_context
from dashboard.services.api_client import fetch_cluster_detail, fetch_clusters
from dashboard.services.i18n import format_cluster_summary, rc_label, t


def render_clusters_page() -> None:
    """Render filterable root-cause cluster cards with redacted samples and sparklines."""
    ctx = get_context()
    render_guardrail_headers(lang=ctx.lang, role_label=ctx.role)
    st.subheader(t("nav_clusters", ctx.lang))

    with st.spinner("Loading root-cause clusters..."):
        clusters = fetch_clusters(
            department=ctx.effective_department,
            district=ctx.effective_district,
            root_cause_type=ctx.search.root_cause_type,
            limit=150,
        )

    if not clusters:
        render_empty_state(t("no_data", ctx.lang))
        return

    df = pd.DataFrame(clusters)
    f1, f2, f3 = st.columns(3)
    sel_dept = f1.selectbox("Department", ["All"] + sorted(df["department"].unique().tolist()), key="cl_dept")
    sel_dist = f2.selectbox("District", ["All"] + sorted(df["district"].unique().tolist()), key="cl_dist")
    sel_rc = f3.selectbox(
        "Root-Cause Taxonomy",
        ["All"] + sorted(df["root_cause_type"].unique().tolist()),
        format_func=lambda x: "All" if x == "All" else rc_label(x, ctx.lang),
        key="cl_rc",
    )

    filtered = df.copy()
    if sel_dept != "All":
        filtered = filtered[filtered["department"] == sel_dept]
    if sel_dist != "All":
        filtered = filtered[filtered["district"] == sel_dist]
    if sel_rc != "All":
        filtered = filtered[filtered["root_cause_type"] == sel_rc]

    if ctx.search.keywords:
        kws = ctx.search.keywords
        mask = filtered.apply(
            lambda r: any(
                kw in (
                    f"{r['department']} {r['district']} {r['block_ward']} {r['category']} "
                    f"{' '.join(r['top_terms'])} {' '.join(r['example_redacted_texts'])}"
                ).lower()
                for kw in kws
            ),
            axis=1,
        )
        if mask.any():
            filtered = filtered[mask]

    if filtered.empty:
        render_empty_state(t("no_data", ctx.lang))
        return

    st.dataframe(
        filtered[
            [
                "id",
                "department",
                "district",
                "block_ward",
                "root_cause_type",
                "root_cause_confidence",
                "grievance_count",
                "repeat_rate",
                "reopen_rate",
                "sla_breach_rate",
            ]
        ].reset_index(drop=True),
        use_container_width=True,
        height=260,
    )

    st.markdown("---")
    chosen_cid = st.selectbox(
        "Select Cluster for Explainable Drill-Down" if ctx.lang == "en" else "विस्तृत विश्लेषण हेतु क्लस्टर चुनें",
        options=filtered["id"].tolist(),
        key="cl_inspect_id",
    )
    detail = fetch_cluster_detail(chosen_cid)
    cl = detail["cluster"]

    tier = "High" if cl["repeat_rate"] >= 0.45 else ("Medium" if cl["repeat_rate"] >= 0.25 else "Low")
    st.markdown(
        f"""
        <div class="nl-card">
            <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:0.5rem;">
                <div>
                    <strong>{cl['id']}</strong> — {cl['block_ward']}, {cl['district']} ({cl['department']})
                </div>
                <div>
                    {priority_badge_html(tier)}
                    <span class="nl-pill nl-pill-review">🧑‍⚖️ {t("human_review", ctx.lang)}</span>
                    <span class="nl-pill nl-pill-shadow">Confidence: {cl['root_cause_confidence']:.2f}</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(format_cluster_summary(cl, lang=ctx.lang))
    st.caption(f"Diagnostic Trace: {cl['root_cause_reasoning']}")
    st.write("**Top Terms:** " + ", ".join(f"`{term}`" for term in cl["top_terms"]))

    c_left, c_right = st.columns([1.2, 1.8])
    with c_left:
        m1, m2 = st.columns(2)
        m1.metric("Complaints", cl["grievance_count"])
        m2.metric("Repeat Rate", f"{cl['repeat_rate']:.1%}")
        m3, m4 = st.columns(2)
        m3.metric("Reopen Rate", f"{cl['reopen_rate']:.1%}")
        m4.metric("Closed→Repeat 14d", f"{cl['closed_repeat_n_days_rate']:.1%}")

    with c_right:
        trend_df = pd.DataFrame(detail["weekly_trend"])
        if not trend_df.empty:
            fig = px.area(
                trend_df,
                x="week_start",
                y=["count", "repeat_count"],
                title="Weekly Cluster Trend Sparkline",
                height=230,
            )
            fig.update_layout(
                margin=dict(l=10, r=10, t=35, b=10),
                paper_bgcolor="#131A2A",
                plot_bgcolor="#131A2A",
                font=dict(color="#E5E7EB"),
                legend=dict(orientation="h", y=1.12),
            )
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("**3 Redacted Example Complaints (Zero Individual PII):**")
    for idx, txt in enumerate(cl["example_redacted_texts"][:3], start=1):
        st.code(f"[{idx}] {txt}", language=None)


render_clusters_page()
