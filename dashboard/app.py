"""Nagrilens MP — Modular Decision-Support Dashboard Entrypoint."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from dashboard.components.theme import inject_dark_theme_css
from dashboard.pages import DashboardContext
from dashboard.services.api_client import get_api_base_url
from dashboard.services.i18n import t
from dashboard.services.search_parser import parse_nl_query
from src.data.taxonomy import DISTRICTS, SUBCATEGORY_SPECS


st.set_page_config(
    page_title="Nagrilens MP — CM Helpline 181 Intelligence",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _render_sidebar() -> DashboardContext:
    with st.sidebar:
        st.markdown("## 🏛️ Nagrilens MP")
        lang_choice = st.radio(
            "Language / भाषा",
            options=["en", "hi"],
            format_func=lambda x: "English" if x == "en" else "हिन्दी",
            horizontal=True,
            key="ui_lang",
        )

        role = st.selectbox(
            t("role_label", lang_choice),
            options=["State Admin", "District Officer", "Department Officer"],
            key="ui_role",
        )

        role_district: Optional[str] = None
        role_dept: Optional[str] = None
        if role == "District Officer":
            role_district = st.selectbox("Assigned District", options=DISTRICTS, key="ui_role_dist")
        elif role == "Department Officer":
            depts = sorted({s.department for s in SUBCATEGORY_SPECS})
            role_dept = st.selectbox("Assigned Department", options=depts, key="ui_role_dept")

        nl_query = st.text_input(
            t("search_label", lang_choice),
            placeholder=t("search_placeholder", lang_choice),
            key="ui_nl_search",
        )
        parsed = parse_nl_query(nl_query)
        if parsed.matched_tags:
            st.caption("Parsed filters: " + " | ".join(f"`{tg}`" for tg in parsed.matched_tags))

        st.markdown("---")
        st.caption(f"API: `{get_api_base_url()}`")
        st.caption("Mode: `SHADOW_MODE = True`")

    return DashboardContext(
        lang=lang_choice,
        role=role,
        department=role_dept,
        district=role_district,
        search=parsed,
    )


def main() -> None:
    inject_dark_theme_css()
    ctx = _render_sidebar()
    st.session_state["dashboard_ctx"] = ctx

    st.title(t("app_title", ctx.lang))
    st.caption(t("app_subtitle", ctx.lang))

    pages = [
        st.Page("pages/overview.py", title=t("nav_overview", ctx.lang), icon="🗺️", default=True),
        st.Page("pages/hotspots.py", title=t("nav_hotspots", ctx.lang), icon="🔥"),
        st.Page("pages/clusters.py", title=t("nav_clusters", ctx.lang), icon="🧬"),
        st.Page("pages/alerts.py", title=t("nav_alerts", ctx.lang), icon="🚨"),
        st.Page("pages/interventions.py", title=t("nav_interventions", ctx.lang), icon="🛠️"),
        st.Page("pages/impact.py", title=t("nav_impact", ctx.lang), icon="📉"),
        st.Page("pages/resolution_quality.py", title=t("nav_quality", ctx.lang), icon="⏱️"),
        st.Page("pages/governance.py", title=t("nav_governance", ctx.lang), icon="🛡️"),
    ]
    nav = st.navigation(pages)
    nav.run()


if __name__ == "__main__":
    main()
