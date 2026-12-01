"""Dark-theme styling, KPI cards, priority badges, guardrail banners, and Excel export."""

from __future__ import annotations

import io
from typing import Optional

import pandas as pd
import streamlit as st

from dashboard.services.i18n import t


def inject_dark_theme_css() -> None:
    """Inject consistent responsive dark-theme styling for cards, badges, and mobile layout."""
    st.markdown(
        """
        <style>
        .nl-banner {
            display: flex;
            flex-wrap: wrap;
            gap: 0.6rem;
            align-items: center;
            justify-content: space-between;
            background: linear-gradient(135deg, #111827 0%, #1E293B 100%);
            border: 1px solid #334155;
            border-left: 4px solid #3B82F6;
            border-radius: 10px;
            padding: 0.75rem 1rem;
            margin-bottom: 1rem;
            font-size: 0.88rem;
            color: #E2E8F0;
        }
        .nl-pill {
            display: inline-block;
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.02em;
        }
        .nl-pill-synth { background: rgba(245, 158, 11, 0.18); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.4); }
        .nl-pill-shadow { background: rgba(59, 130, 246, 0.18); color: #93C5FD; border: 1px solid rgba(59, 130, 246, 0.4); }
        .nl-pill-review { background: rgba(168, 85, 247, 0.18); color: #D8B4FE; border: 1px solid rgba(168, 85, 247, 0.4); }
        .nl-badge-high { background: rgba(239, 68, 68, 0.20); color: #FCA5A5; border: 1px solid rgba(239, 68, 68, 0.45); }
        .nl-badge-medium { background: rgba(245, 158, 11, 0.20); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.45); }
        .nl-badge-low { background: rgba(16, 185, 129, 0.20); color: #6EE7B7; border: 1px solid rgba(16, 185, 129, 0.45); }
        .nl-card {
            background: #131A2A;
            border: 1px solid #243047;
            border-radius: 10px;
            padding: 0.9rem 1rem;
            margin-bottom: 0.75rem;
        }
        .nl-empty {
            background: #131A2A;
            border: 1px dashed #334155;
            border-radius: 10px;
            padding: 1.5rem;
            text-align: center;
            color: #94A3B8;
        }
        @media (max-width: 768px) {
            .nl-banner { font-size: 0.80rem; padding: 0.6rem 0.75rem; }
            .stMetric { background: #131A2A; padding: 0.5rem; border-radius: 8px; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_guardrail_headers(lang: str = "en", role_label: Optional[str] = None) -> None:
    """Render persistent synthetic-data and shadow-mode guardrail banner."""
    role_html = f"<span class='nl-pill nl-pill-review'>{role_label}</span>" if role_label else ""
    st.markdown(
        f"""
        <div class="nl-banner">
            <div>
                <span class="nl-pill nl-pill-shadow">🛡️ {t("shadow_banner", lang)}</span>
            </div>
            <div style="display:flex; gap:0.4rem; flex-wrap:wrap;">
                {role_html}
                <span class="nl-pill nl-pill-synth">🧪 {t("synthetic_badge", lang)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def priority_badge_html(tier: str) -> str:
    """Return an HTML priority badge for High, Medium, or Low."""
    norm = (tier or "Low").strip().lower()
    cls = "nl-badge-high" if norm == "high" else ("nl-badge-medium" if norm == "medium" else "nl-badge-low")
    return f"<span class='nl-pill {cls}'>{tier}</span>"


def render_empty_state(message: str) -> None:
    """Display a clean empty-state card when filters return zero rows."""
    st.markdown(f"<div class='nl-empty'>{message}</div>", unsafe_allow_html=True)


def dataframe_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Hotspots") -> bytes:
    """Serialize a pandas DataFrame into an .xlsx byte buffer using openpyxl."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
    return buf.getvalue()
