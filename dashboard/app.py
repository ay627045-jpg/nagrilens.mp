"""Streamlit dashboard for CM Helpline 181 Grievance Root-Cause Intelligence (Shadow Mode)."""

from __future__ import annotations

import os
from typing import Any, Dict, List

import httpx
import pandas as pd
import plotly.express as px
import streamlit as st


API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

st.set_page_config(
    page_title="Nagrilens MP — CM Helpline 181 Intelligence",
    page_icon="🏛️",
    layout="wide",
)


def api_get(path: str, params: Dict[str, Any] | None = None) -> Any:
    """Fetch JSON data from the FastAPI backend."""
    with httpx.Client(timeout=15.0) as client:
        resp = client.get(f"{API_BASE_URL}{path}", params=params)
        resp.raise_for_status()
        return resp.json()


def api_post(path: str, payload: Dict[str, Any]) -> Any:
    """Submit JSON payload to the FastAPI backend."""
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(f"{API_BASE_URL}{path}", json=payload)
        resp.raise_for_status()
        return resp.json()


def main() -> None:
    st.title("Nagrilens MP — CM Helpline 181 Root-Cause Intelligence")
    st.caption(
        "Goal: Reduce repeat complaints by detecting recurring service-delivery root causes "
        "and recommending preventive interventions."
    )

    try:
        overview = api_get("/api/overview")
    except Exception as exc:
        st.error(
            f"Unable to reach FastAPI backend at `{API_BASE_URL}`. "
            f"Start the API first (`uvicorn src.api.main:app`). Error: {exc}"
        )
        st.stop()

    # Guardrail banner
    st.info(
        f"**SHADOW MODE ACTIVE (`shadow_mode={overview['shadow_mode']}`)** | "
        f"Model `{overview['model_version']}` | "
        "System recommends & logs only (no automated ticket or officer action). "
        "All texts are PII-redacted and all map/table locations are block/ward aggregated."
    )

    # Top KPI strip
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("De-identified Grievances", f"{overview['total_grievances']:,}")
    k2.metric("Repeat Rate", f"{overview['overall_repeat_rate']:.1%}")
    k3.metric("Reopen Rate", f"{overview['overall_reopen_rate']:.1%}")
    k4.metric("Issue Threads", f"{overview['issue_threads_count']:,}")
    k5.metric("Root-Cause Clusters", f"{overview['clusters_count']:,}")
    k6.metric(
        "Classifier Macro F1",
        f"{overview['sub_category_macro_f1']:.3f}" if overview.get("sub_category_macro_f1") else "N/A",
    )

    tabs = st.tabs(
        [
            "1. MP Geospatial Map",
            "2. Recurring Clusters & Drill-Down",
            "3. Resolution Quality & Threads",
            "4. Emerging Issue Alerts",
            "5. Interventions, Feedback & Audit",
        ]
    )

    # --- TAB 1: Geospatial Map ---
    with tabs[0]:
        st.subheader("Madhya Pradesh District & Block/Ward Hotspot Map (Aggregated Only)")
        geo_data: List[Dict[str, Any]] = api_get("/api/geospatial")
        if not geo_data:
            st.warning("No geospatial aggregates available yet.")
        else:
            geo_df = pd.DataFrame(geo_data)
            fig = px.scatter_mapbox(
                geo_df,
                lat="lat",
                lon="lon",
                size="grievance_count",
                color="repeat_rate",
                color_continuous_scale="YlOrRd",
                hover_name="block_ward",
                hover_data={
                    "district": True,
                    "top_department": True,
                    "grievance_count": True,
                    "repeat_rate": ":.1%",
                    "reopen_rate": ":.1%",
                    "alert_count": True,
                    "lat": False,
                    "lon": False,
                },
                zoom=5.4,
                center={"lat": 23.6, "lon": 78.2},
                height=520,
            )
            fig.update_layout(mapbox_style="open-street-map", margin={"r": 0, "t": 0, "l": 0, "b": 0})
            st.plotly_chart(fig, use_container_width=True)

            st.markdown("#### Top Aggregated Block/Ward Hotspots by Repeat Rate")
            st.dataframe(
                geo_df.sort_values(["repeat_rate", "grievance_count"], ascending=False)
                .head(20)
                .reset_index(drop=True),
                use_container_width=True,
            )

    # --- TAB 2: Recurring Clusters & Detail View ---
    with tabs[1]:
        st.subheader("Top Recurring Root-Cause Clusters")
        all_clusters: List[Dict[str, Any]] = api_get("/api/clusters", params={"limit": 150})
        if not all_clusters:
            st.warning("No root-cause clusters detected.")
        else:
            cl_df = pd.DataFrame(all_clusters)
            f1, f2, f3 = st.columns(3)
            dept_opt = ["All"] + sorted(cl_df["department"].unique().tolist())
            dist_opt = ["All"] + sorted(cl_df["district"].unique().tolist())
            rc_opt = ["All"] + sorted(cl_df["root_cause_type"].unique().tolist())

            sel_dept = f1.selectbox("Department", dept_opt)
            sel_dist = f2.selectbox("District", dist_opt)
            sel_rc = f3.selectbox("Root-Cause Taxonomy", rc_opt)

            filtered = cl_df.copy()
            if sel_dept != "All":
                filtered = filtered[filtered["department"] == sel_dept]
            if sel_dist != "All":
                filtered = filtered[filtered["district"] == sel_dist]
            if sel_rc != "All":
                filtered = filtered[filtered["root_cause_type"] == sel_rc]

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
            )

            if not filtered.empty:
                st.markdown("---")
                st.markdown("### Cluster Detail View")
                cluster_ids = filtered["id"].tolist()
                chosen_cid = st.selectbox("Inspect Cluster ID", cluster_ids)
                detail = api_get(f"/api/clusters/{chosen_cid}")
                cinfo = detail["cluster"]

                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Cluster Size", cinfo["grievance_count"])
                c2.metric("Repeat Rate", f"{cinfo['repeat_rate']:.1%}")
                c3.metric("Reopen Rate", f"{cinfo['reopen_rate']:.1%}")
                c4.metric("Closed→Repeat (14d)", f"{cinfo['closed_repeat_n_days_rate']:.1%}")

                st.write(
                    f"**Location:** {cinfo['block_ward']}, {cinfo['district']} | "
                    f"**Department:** {cinfo['department']} ({cinfo['category']})"
                )
                st.write(
                    f"**Mapped Root Cause:** `{cinfo['root_cause_type']}` "
                    f"(Confidence: `{cinfo['root_cause_confidence']:.2f}` | "
                    "Label: **Human Review Required**)"
                )
                st.write(f"**Reasoning:** {cinfo['root_cause_reasoning']}")
                st.write("**Top Extracted Terms:** " + ", ".join(f"`{t}`" for t in cinfo["top_terms"]))

                trend_df = pd.DataFrame(detail["weekly_trend"])
                if not trend_df.empty:
                    fig_tr = px.bar(
                        trend_df,
                        x="week_start",
                        y=["count", "repeat_count"],
                        barmode="group",
                        title="Weekly Complaint & Repeat Volume",
                    )
                    st.plotly_chart(fig_tr, use_container_width=True)

                st.markdown("**Sample Redacted Grievances (Zero PII):**")
                for idx, txt in enumerate(cinfo["example_redacted_texts"], start=1):
                    st.code(f"[{idx}] {txt}", language=None)

    # --- TAB 3: Resolution Quality & Duplicate Threads ---
    with tabs[2]:
        st.subheader("Resolution-Quality Signals & Duplicate Issue Threads")
        rq = api_get("/api/resolution-quality")
        dept_df = pd.DataFrame(rq["by_department"])
        if not dept_df.empty:
            fig_rq = px.bar(
                dept_df,
                x="group_key",
                y=["median_close_days", "sla_target_days"],
                barmode="group",
                title="Median Time-to-Close vs. Department SLA Target (Days)",
                labels={"group_key": "Department", "value": "Days"},
            )
            st.plotly_chart(fig_rq, use_container_width=True)
            st.markdown("#### Department Resolution Quality Breakdown")
            st.dataframe(dept_df, use_container_width=True)

        loc_df = pd.DataFrame(rq["top_hotspot_locations"])
        if not loc_df.empty:
            st.markdown(
                f"#### Blocks with Highest 'Closed but Repeated Within {rq['repeat_window_days']} Days' Rate"
            )
            st.dataframe(loc_df, use_container_width=True)

        threads = api_get("/api/threads", params={"limit": 30})
        if threads:
            st.markdown("#### Top Linked Near-Duplicate Issue Threads")
            st.dataframe(pd.DataFrame(threads), use_container_width=True)

    # --- TAB 4: Emerging Issue Alerts ---
    with tabs[3]:
        st.subheader("Emerging-Issue & Trend Anomaly Alerts")
        sev = st.selectbox("Filter Severity", ["All", "critical", "high", "medium"])
        params = {} if sev == "All" else {"severity": sev}
        alerts = api_get("/api/alerts", params=params)
        if not alerts:
            st.info("No alerts match the selected filter.")
        else:
            al_df = pd.DataFrame(alerts)
            fig_al = px.bar(
                al_df.head(20),
                x="block_ward",
                y=["baseline_count", "observed_count"],
                barmode="group",
                color_discrete_sequence=["#636EFA", "#EF553B"],
                title="Top Emerging Spikes: 3-Day Observed vs. Rolling Baseline",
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
                        "alert_date",
                        "baseline_count",
                        "observed_count",
                        "z_score",
                        "summary",
                    ]
                ],
                use_container_width=True,
            )

    # --- TAB 5: Interventions, Officer Feedback & Audit Log ---
    with tabs[4]:
        st.subheader("Preventive Interventions Tracker & Officer Feedback (Shadow Mode)")
        interventions: List[Dict[str, Any]] = api_get("/api/interventions", params={"limit": 100})
        if not interventions:
            st.warning("No intervention recommendations generated yet.")
        else:
            iv_df = pd.DataFrame(interventions)
            m1, m2, m3 = st.columns(3)
            m1.metric("Total Recommendations", len(iv_df))
            m2.metric(
                "Accepted / Edited",
                int(iv_df["officer_decision"].isin(["accepted", "edited"]).sum()),
            )
            m3.metric("Actions Closed", int((iv_df["action_status"] == "closed").sum()))

            # Before vs After Repeat Rate chart where after_repeat_rate is recorded
            tracked = iv_df[iv_df["after_repeat_rate"].notna()]
            if not tracked.empty:
                fig_ba = px.bar(
                    tracked,
                    x="id",
                    y=["before_repeat_rate", "after_repeat_rate"],
                    barmode="group",
                    title="Repeat-Complaint Rate: Before vs. After Recorded Action",
                )
                st.plotly_chart(fig_ba, use_container_width=True)

            st.markdown("#### Recommendation Queue")
            st.dataframe(
                iv_df[
                    [
                        "id",
                        "cluster_id",
                        "department",
                        "district",
                        "block_ward",
                        "root_cause_type",
                        "confidence_score",
                        "human_review_required",
                        "officer_decision",
                        "action_status",
                        "before_repeat_rate",
                        "after_repeat_rate",
                    ]
                ],
                use_container_width=True,
            )

            st.markdown("---")
            st.markdown("### Officer Review & Feedback Form")
            sel_iv_id = st.selectbox("Select Intervention ID", iv_df["id"].tolist())
            current_iv = next(x for x in interventions if x["id"] == sel_iv_id)

            st.warning(
                f"**HUMAN REVIEW REQUIRED** | Confidence: `{current_iv['confidence_score']:.2f}` | "
                f"Source: `{current_iv['source']}`"
            )
            st.write(f"**Recommended Action:** {current_iv['recommended_action']}")
            st.write(f"**Explanation (Why):** {current_iv['explanation']}")

            with st.form("officer_feedback_form"):
                decision = st.radio(
                    "Officer Decision",
                    options=["accepted", "edited", "rejected"],
                    horizontal=True,
                )
                edited_action = st.text_area(
                    "Edited Action (required if 'edited')",
                    value=current_iv.get("edited_action") or "",
                )
                action_taken = st.text_area(
                    "Field Action Taken / Notes",
                    value=current_iv.get("action_taken") or "",
                )
                action_status = st.selectbox(
                    "Action Closure Status",
                    options=["pending", "in_progress", "closed"],
                    index=["pending", "in_progress", "closed"].index(
                        current_iv.get("action_status", "pending")
                    ),
                )
                after_rate = st.number_input(
                    "Observed Post-Intervention Repeat Rate (0.0 – 1.0, optional)",
                    min_value=0.0,
                    max_value=1.0,
                    value=float(current_iv.get("after_repeat_rate") or max(0.05, current_iv["before_repeat_rate"] * 0.4)),
                    step=0.01,
                )
                officer_notes = st.text_input("Audit Rationale / Remarks")
                submitted = st.form_submit_button("Submit Officer Decision (Logs to Audit Trail)")

                if submitted:
                    try:
                        api_post(
                            f"/api/interventions/{sel_iv_id}/feedback",
                            {
                                "officer_decision": decision,
                                "edited_action": edited_action or None,
                                "action_taken": action_taken or None,
                                "action_status": action_status,
                                "after_repeat_rate": after_rate if action_status == "closed" else None,
                                "officer_notes": officer_notes or None,
                            },
                        )
                        st.success(f"Recorded `{decision}` for {sel_iv_id} in shadow-mode audit log.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Failed to submit feedback: {exc}")

            st.markdown("#### Recent Shadow-Mode Audit Log")
            audit_rows = api_get("/api/audit-logs", params={"limit": 25})
            if audit_rows:
                st.dataframe(pd.DataFrame(audit_rows), use_container_width=True)


if __name__ == "__main__":
    main()
