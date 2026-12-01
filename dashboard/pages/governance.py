"""Governance, Privacy PII Redaction Stats, and Immutable Shadow-Mode Audit Log page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.theme import render_guardrail_headers
from dashboard.pages import get_context
from dashboard.services.api_client import fetch_audit_logs, fetch_governance_stats
from dashboard.services.i18n import t


def render_governance_page() -> None:
    """Render PII redaction totals, shadow-mode guardrails, and audit trail."""
    ctx = get_context()
    render_guardrail_headers(lang=ctx.lang, role_label=ctx.role)
    st.subheader(t("nav_governance", ctx.lang))

    st.success(
        "**Shadow-Mode & Non-Punitive Charter:** System only recommends, never executes automated "
        "ticket closures or adverse actions against citizens or officers. All locations are aggregated "
        "to block/ward level and free texts are PII-redacted prior to embedding or storage."
    )

    with st.spinner("Loading governance & audit telemetry..."):
        stats = fetch_governance_stats()
        logs = fetch_audit_logs(limit=100)

    pii = stats["pii_redacted_totals"]
    g1, g2, g3, g4, g5, g6 = st.columns(6)
    g1.metric("Phones Redacted", f"{pii.get('phone', 0):,}")
    g2.metric("Aadhaar Redacted", f"{pii.get('aadhaar', 0):,}")
    g3.metric("Names Redacted", f"{pii.get('name', 0):,}")
    g4.metric("Addresses Redacted", f"{pii.get('address', 0):,}")
    g5.metric("Emails / IDs Redacted", f"{pii.get('email', 0) + pii.get('id', 0):,}")
    g6.metric("Audit Events", f"{stats['total_audit_events']:,}")

    pii_df = pd.DataFrame(
        [{"entity": k.title(), "redacted_count": v} for k, v in pii.items()]
    )
    fig_pii = px.bar(
        pii_df,
        x="entity",
        y="redacted_count",
        title="PII Entities Automatically Scrubbed Prior to NLP & Storage",
        height=280,
    )
    fig_pii.update_layout(paper_bgcolor="#131A2A", plot_bgcolor="#131A2A", font=dict(color="#E5E7EB"))
    st.plotly_chart(fig_pii, use_container_width=True)

    st.markdown("### Immutable Model & Officer Decision Audit Log")
    if logs:
        st.dataframe(pd.DataFrame(logs), use_container_width=True, height=400)
    else:
        st.info("No audit records logged yet.")


render_governance_page()
