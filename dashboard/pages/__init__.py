"""Shared context and modular page views for Nagrilens MP dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import streamlit as st

from dashboard.services.search_parser import ParsedSearchQuery


@dataclass(frozen=True)
class DashboardContext:
    """Active role, language, and parsed NL search context shared across pages."""

    lang: str
    role: str
    department: Optional[str]
    district: Optional[str]
    search: ParsedSearchQuery

    @property
    def effective_department(self) -> Optional[str]:
        return self.department or self.search.department

    @property
    def effective_district(self) -> Optional[str]:
        return self.district or self.search.district


def get_context() -> DashboardContext:
    """Retrieve active DashboardContext from Streamlit session state."""
    ctx = st.session_state.get("dashboard_ctx")
    if isinstance(ctx, DashboardContext):
        return ctx
    return DashboardContext(
        lang="en",
        role="State Admin",
        department=None,
        district=None,
        search=ParsedSearchQuery(raw_query=""),
    )
