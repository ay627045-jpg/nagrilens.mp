"""Emerging Alerts & 2-4 Week Repeat-Risk Early-Warning Forecast page."""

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
from dashboard.services.api_client import fetch_alerts, fetch_forecast
from dashboard.services.i18n import t


def render_alerts_page() -> None:
    """Render anomaly alerts with TTD metrics plus 2-4 week repeat-risk forecast."""
    ctx = get_context()
    render_guardrail_headers(lang=ctx.lang, role_label=ctx.role)
    st.subheader(t("nav_alerts", ctx.lang))

    sev_filter = st.selectbox(
        "Filter Alert Severity",
        options=["All", "critical", "high", "medium"],
        key="al_sev",
    )

    with st.spinner("Scanning emerging anomalies and forecasts..."):
        alerts = fetch_alerts(
            severity=None if sev_filter == "All" else sev_filter,
            department=ctx.effective_department,
            district=ctx.effective_district,
        )
        forecasts = fetch_forecast(
            department=ctx.effective_department,
            district=ctx.effective_district,
        )

    st.markdown("### 1. Emerging-Issue Alerts & Time-to-Detect (TTD)")
    if not alerts:
        render_empty_state(t("no_data", ctx.lang))
    else:
        al_df = pd.DataFrame(alerts)
        al_df["detection_date"] = pd.to_datetime(al_df["alert_date"]).dt.date
        al_df["onset_date"] = pd.to_datetime(al_df["pattern_start_date"]).dt.date

        planted_al = al_df[al_df["planted_pattern_id"].notna()]
        a1, a2, a3 = st.columns(3)
        a1.metric("Active Anomaly Alerts", len(al_df))
        a2.metric("Critical Alerts", int((al_df["severity"] == "critical").sum()))
        mean_ttd = planted_al["time_to_detect_days"].mean() if not planted_al.empty else al_df["time_to_detect_days"].mean()
        a3.metric("Avg Time-to-Detect", f"{mean_ttd:.2f} days")

        fig_al = px.bar(
            al_df.head(15),
            x="block_ward",
            y=["baseline_count", "observed_count"],
            barmode="group",
            color_discrete_sequence=["#60A5FA", "#F87171"],
            title="Top Anomaly Spikes: Observed 3-Day Volume vs. 14-Day Rolling Baseline",
            height=320,
        )
        fig_al.update_layout(
            paper_bgcolor="#131A2A",
            plot_bgcolor="#131A2A",
            font=dict(color="#E5E7EB"),
        )
        st.plotly_chart(fig_al, use_container_width=True)

        st.dataframe(
            al_df[
                [
                    "id",
                    "severity",
                    "department",
                    "district",
                    "block_ward",
                    "onset_date",
                    "detection_date",
                    "time_to_detect_days",
                    "baseline_count",
                    "observed_count",
                    "z_score",
                    "summary",
                ]
            ].reset_index(drop=True),
            use_container_width=True,
        )

    st.markdown("---")
    st.markdown("### 2. Early-Warning Forecast (Next 2–4 Weeks Expected Repeat Risk)")
    st.caption(
        "Forecast combines recent 14-day momentum against 28-day rolling baseline (statistical estimate)."
    )
    if not forecasts:
        render_empty_state(t("no_data", ctx.lang))
    else:
        fc_df = pd.DataFrame(forecasts)
        hi = int((fc_df["risk_tier"] == "High").sum())
        med = int((fc_df["risk_tier"] == "Medium").sum())
        st.markdown(
            f"{priority_badge_html('High')} <b>{hi} High-Risk Blocks</b> &nbsp; "
            f"{priority_badge_html('Medium')} <b>{med} Medium-Risk Blocks</b>",
            unsafe_allow_html=True,
        )
        st.dataframe(fc_df, use_container_width=True)


render_alerts_page()
