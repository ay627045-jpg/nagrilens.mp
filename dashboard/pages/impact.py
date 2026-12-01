"""Impact Evaluation page: Before/After Repeat Rate & Control Wards Difference-in-Differences."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.theme import render_empty_state, render_guardrail_headers
from dashboard.components.what_if import render_what_if_panel
from dashboard.pages import get_context
from dashboard.services.api_client import fetch_clusters, fetch_impact, fetch_interventions
from dashboard.services.i18n import t


def render_impact_page() -> None:
    """Render before/after and Difference-in-Differences comparison vs. control wards."""
    ctx = get_context()
    render_guardrail_headers(lang=ctx.lang, role_label=ctx.role)
    st.subheader(t("nav_impact", ctx.lang))

    with st.spinner("Loading intervention impact data..."):
        interventions = fetch_interventions(
            department=ctx.effective_department,
            district=ctx.effective_district,
            limit=100,
        )

    if not interventions:
        render_empty_state(t("no_data", ctx.lang))
        return

    # Sort closed/reviewed interventions first for immediate inspection
    sorted_ivs = sorted(
        interventions,
        key=lambda x: (x.get("after_repeat_rate") is not None, x.get("before_repeat_rate", 0.0)),
        reverse=True,
    )
    labels = {
        iv["id"]: (
            f"{iv['id']} | {iv['district']} / {iv['block_ward']} ({iv['department']}) "
            f"[{iv['action_status']}]"
        )
        for iv in sorted_ivs
    }
    chosen_iv = st.selectbox(
        "Select Intervention to Evaluate Impact",
        options=list(labels.keys()),
        format_func=lambda k: labels[k],
        key="imp_iv_select",
    )

    impact = fetch_impact(chosen_iv)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Treated Pre-Action Repeat", f"{impact['treated_before_rate']:.1%}")
    m2.metric(
        "Treated Post-Action Repeat",
        f"{impact['treated_after_rate']:.1%}" if impact["treated_after_rate"] is not None else "Pending Closure",
    )
    ctrl_delta = (impact["control_after_rate"] - impact["control_before_rate"]) * 100.0
    m3.metric(
        "Control Wards Change",
        f"{impact['control_after_rate']:.1%}",
        delta=f"{ctrl_delta:+.1f} pp",
        delta_color="inverse",
    )
    did = impact.get("did_effect_pp")
    m4.metric(
        "DiD Net Effect (pp)",
        f"{did:+.1f} pp" if did is not None else "Pending",
        delta="Reduction vs. Control" if (did is not None and did < 0) else None,
        delta_color="inverse",
    )

    st.info(f"**Confidence Note:** {impact['confidence_note']}")
    st.caption(
        f"**Treated:** {impact['treated_block']} | **Matched Control Wards:** "
        + (", ".join(impact["control_blocks"]) or "None")
    )

    series_df = pd.DataFrame(impact["weekly_series"])
    if not series_df.empty:
        fig = px.line(
            series_df,
            x="week",
            y=["treated_repeat_rate", "control_repeat_rate"],
            markers=True,
            title="Weekly Repeat-Complaint Rate: Treated Block vs. Control Wards",
            labels={"value": "Repeat Rate", "week": "ISO Week", "variable": "Group"},
            height=360,
        )
        fig.update_yaxes(tickformat=".0%")
        fig.update_layout(
            paper_bgcolor="#131A2A",
            plot_bgcolor="#131A2A",
            font=dict(color="#E5E7EB"),
        )
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")
    clusters = fetch_clusters(
        department=ctx.effective_department,
        district=ctx.effective_district,
        limit=40,
    )
    render_what_if_panel(clusters, lang=ctx.lang)


render_impact_page()
