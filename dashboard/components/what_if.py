"""Interactive What-If repeat-complaint reduction estimator (explicitly labeled estimate)."""

from __future__ import annotations

from typing import Any, Dict, List

import streamlit as st

from dashboard.services.i18n import rc_label


# Conservative heuristic reduction ranges per root-cause intervention type
_REDUCTION_RANGES: Dict[str, tuple[float, float]] = {
    "closure_without_resolution": (0.45, 0.70),
    "infrastructure_fault": (0.40, 0.65),
    "process_failure": (0.35, 0.60),
    "resource_gap": (0.30, 0.55),
    "coordination_gap": (0.35, 0.58),
}


def render_what_if_panel(clusters: List[Dict[str, Any]], lang: str = "en") -> None:
    """Render What-If simulation estimating repeat complaints prevented under an intervention."""
    st.markdown("### What-If Preventive Impact Simulator" if lang == "en" else "### संभावित प्रभाव अनुमान (What-If)")
    st.warning(
        "**ESTIMATE ONLY:** Projected reductions below are heuristic ranges based on synthetic "
        "root-cause playbooks, not guaranteed field outcomes."
        if lang == "en"
        else "**केवल अनुमान:** नीचे दिए गए आंकड़े सिंथेटिक/प्रारंभिक मॉडल पर आधारित अनुमान हैं, गारंटी नहीं।"
    )

    if not clusters:
        st.info("No clusters available for simulation.")
        return

    labels = {
        c["id"]: f"{c['id']} — {c['district']} / {c['block_ward']} ({rc_label(c['root_cause_type'], lang)})"
        for c in clusters[:40]
    }
    chosen_id = st.selectbox(
        "Target Root-Cause Cluster" if lang == "en" else "लक्षित क्लस्टर चुनें",
        options=list(labels.keys()),
        format_func=lambda cid: labels[cid],
        key="what_if_cluster_select",
    )
    cl = next(c for c in clusters if c["id"] == chosen_id)

    coverage = st.slider(
        "Field Execution / Compliance Coverage (%)" if lang == "en" else "मैदानी क्रियान्वयन कवरेज (%)",
        min_value=40,
        max_value=100,
        value=80,
        step=5,
        key="what_if_coverage_slider",
    )

    current_repeats = int(round(cl["grievance_count"] * cl["repeat_rate"]))
    low_eff, high_eff = _REDUCTION_RANGES.get(cl["root_cause_type"], (0.30, 0.50))
    cov_factor = coverage / 100.0
    prevented_low = int(round(current_repeats * low_eff * cov_factor))
    prevented_high = int(round(current_repeats * high_eff * cov_factor))
    post_rate_low = max(0.03, cl["repeat_rate"] * (1.0 - high_eff * cov_factor))
    post_rate_high = max(0.05, cl["repeat_rate"] * (1.0 - low_eff * cov_factor))

    w1, w2, w3 = st.columns(3)
    w1.metric("Current Repeat Volume (Cluster)", f"{current_repeats} / {cl['grievance_count']}")
    w2.metric("Estimated Repeats Prevented", f"{prevented_low} – {prevented_high}")
    w3.metric("Estimated Post-Action Repeat Rate", f"{post_rate_low:.1%} – {post_rate_high:.1%}")
