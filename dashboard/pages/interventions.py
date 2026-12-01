"""Interventions workflow page: Accept / Reject / Edit, Action Owner, Due Date & Closure Rate."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pandas as pd
import streamlit as st

from dashboard.components.theme import render_empty_state, render_guardrail_headers
from dashboard.pages import get_context
from dashboard.services.api_client import fetch_interventions, post_officer_feedback
from dashboard.services.i18n import rc_label, t


def render_interventions_page() -> None:
    """Render preventive intervention queue and officer feedback form."""
    ctx = get_context()
    render_guardrail_headers(lang=ctx.lang, role_label=ctx.role)
    st.subheader(t("nav_interventions", ctx.lang))

    with st.spinner("Loading intervention recommendations..."):
        interventions = fetch_interventions(
            department=ctx.effective_department,
            district=ctx.effective_district,
            limit=150,
        )

    if not interventions:
        render_empty_state(t("no_data", ctx.lang))
        return

    df = pd.DataFrame(interventions)
    accepted_n = int(df["officer_decision"].isin(["accepted", "edited"]).sum())
    closed_n = int((df["action_status"] == "closed").sum())
    closure_rate = closed_n / max(1, accepted_n) if accepted_n else 0.0

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Recommendations", len(df))
    k2.metric("Accepted / Edited", accepted_n)
    k3.metric("Actions Closed", closed_n)
    k4.metric("Action Closure Rate", f"{closure_rate:.1%}")

    st.dataframe(
        df[
            [
                "id",
                "cluster_id",
                "department",
                "district",
                "block_ward",
                "root_cause_type",
                "confidence_score",
                "officer_decision",
                "action_owner",
                "due_date",
                "action_status",
                "before_repeat_rate",
                "after_repeat_rate",
            ]
        ].reset_index(drop=True),
        use_container_width=True,
        height=280,
    )

    st.markdown("---")
    st.markdown("### Officer Review & Action Assignment (Shadow Mode)")
    sel_id = st.selectbox("Select Intervention ID", df["id"].tolist(), key="iv_select_id")
    cur = next(x for x in interventions if x["id"] == sel_id)

    st.markdown(
        f"""
        <div class="nl-card">
            <span class="nl-pill nl-pill-review">🧑‍⚖️ {t("human_review", ctx.lang)}</span>
            <span class="nl-pill nl-pill-shadow">Confidence: {cur['confidence_score']:.2f}</span>
            <span class="nl-pill nl-pill-synth">{rc_label(cur['root_cause_type'], ctx.lang)}</span>
            <p style="margin-top:0.6rem;"><strong>Recommended Action:</strong> {cur['recommended_action']}</p>
            <p style="color:#94A3B8; font-size:0.88rem;"><strong>Why Recommended:</strong> {cur['explanation']}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.form("iv_feedback_form"):
        f1, f2, f3 = st.columns(3)
        decision = f1.radio(
            "Officer Decision",
            options=["accepted", "edited", "rejected"],
            index=["accepted", "edited", "rejected"].index(
                cur["officer_decision"] if cur["officer_decision"] in ("accepted", "edited", "rejected") else "accepted"
            ),
            horizontal=True,
        )
        action_owner = f2.text_input(
            "Action Owner (Role / Office Only)",
            value=cur.get("action_owner") or f"{cur['department']} Block Nodal Officer",
        )
        default_due = (
            pd.to_datetime(cur["due_date"]).date()
            if cur.get("due_date")
            else date.today()
        )
        due_dt = f3.date_input("Target Due Date", value=default_due)

        edited_action = st.text_area(
            "Edited Action (required if 'edited')",
            value=cur.get("edited_action") or "",
        )
        action_taken = st.text_area(
            "Field Action Taken",
            value=cur.get("action_taken") or "",
        )
        c_stat, c_rate = st.columns(2)
        action_status = c_stat.selectbox(
            "Action Status",
            options=["pending", "in_progress", "closed"],
            index=["pending", "in_progress", "closed"].index(cur.get("action_status", "pending")),
        )
        after_rate = c_rate.number_input(
            "Observed Post-Action Repeat Rate (0.0 – 1.0, used when closed)",
            min_value=0.0,
            max_value=1.0,
            value=float(cur.get("after_repeat_rate") or max(0.05, round(cur["before_repeat_rate"] * 0.42, 2))),
            step=0.01,
        )
        notes = st.text_input("Officer Review Notes (Logged to Audit Trail)")
        submitted = st.form_submit_button("Save Officer Decision (Logs to Audit Trail)")

        if submitted:
            try:
                due_iso = datetime.combine(due_dt, datetime.min.time(), tzinfo=timezone.utc).isoformat()
                post_officer_feedback(
                    sel_id,
                    {
                        "officer_decision": decision,
                        "edited_action": edited_action or None,
                        "action_taken": action_taken or None,
                        "action_status": action_status,
                        "action_owner": action_owner or None,
                        "due_date": due_iso,
                        "after_repeat_rate": after_rate if action_status == "closed" else None,
                        "officer_notes": notes or None,
                    },
                )
                st.success(f"Logged `{decision}` ({action_status}) for {sel_id} into shadow-mode audit log.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save decision: {exc}")


render_interventions_page()
