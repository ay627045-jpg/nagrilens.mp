"""Interactive Madhya Pradesh district choropleth and block/ward drill-down map."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.theme import render_empty_state


GEOJSON_PATH = Path(__file__).resolve().parent.parent / "assets" / "mp_districts.geojson"

METRIC_LABELS: Dict[str, str] = {
    "repeat_rate": "Repeat Rate",
    "reopen_rate": "Reopen Rate",
    "grievance_count": "Grievance Volume",
    "alert_count": "Emerging Alerts",
}


@st.cache_data(show_spinner=False)
def load_mp_geojson() -> Dict[str, Any]:
    """Load vendored Madhya Pradesh district boundary GeoJSON."""
    return json.loads(GEOJSON_PATH.read_text(encoding="utf-8"))


def render_mp_map(
    geo_overall: List[Dict[str, Any]],
    geo_timeseries: List[Dict[str, Any]],
    lang: str = "en",
    selected_district_filter: Optional[str] = None,
) -> Optional[str]:
    """Render MP-locked choropleth + block/ward bubble map with time slider & click drill-down."""
    if not geo_overall:
        render_empty_state("No aggregated geospatial data available for active filters.")
        return None

    mp_geo = load_mp_geojson()
    all_mp_districts = [f["properties"]["district"] for f in mp_geo["features"]]

    c1, c2, c3 = st.columns([1.2, 1.0, 1.8])
    metric = c1.selectbox(
        "Map Metric" if lang == "en" else "मानचित्र मीट्रिक",
        options=list(METRIC_LABELS.keys()),
        format_func=lambda k: METRIC_LABELS[k],
        key="mp_map_metric",
    )
    granularity = c2.radio(
        "Time Granularity" if lang == "en" else "समय अंतराल",
        options=["All Periods", "month", "week"],
        format_func=lambda x: {"All Periods": "All (6M)", "month": "Monthly", "week": "Weekly"}[x],
        horizontal=True,
        key="mp_map_granularity",
    )

    if granularity == "All Periods" or not geo_timeseries:
        df = pd.DataFrame(geo_overall)
        active_period = "All Periods (Jun–Nov 2026)"
    else:
        ts_df = pd.DataFrame(geo_timeseries)
        periods = sorted(ts_df["period"].unique().tolist())
        if len(periods) > 1:
            active_period = c3.select_slider(
                "Time Trend Slider" if lang == "en" else "समय स्लाइडर",
                options=periods,
                value=periods[-1],
                key="mp_map_time_slider",
            )
            df = ts_df[ts_df["period"] == active_period].copy()
        else:
            active_period = periods[0] if periods else "N/A"
            df = ts_df

    if df.empty:
        render_empty_state(f"No records found for period `{active_period}`.")
        return None

    # Aggregate district-level values for Choropleth across all 52 MP districts
    dist_agg = (
        df.groupby("district", as_index=False)
        .agg(
            grievance_count=("grievance_count", "sum"),
            repeat_rate=("repeat_rate", "mean"),
            reopen_rate=("reopen_rate", "mean"),
            alert_count=("alert_count", "sum"),
        )
    )
    base_df = pd.DataFrame({"district": all_mp_districts})
    chor_df = base_df.merge(dist_agg, on="district", how="left").fillna(
        {"grievance_count": 0, "repeat_rate": 0.0, "reopen_rate": 0.0, "alert_count": 0}
    )

    is_rate = metric in ("repeat_rate", "reopen_rate")
    colorscale = "YlOrRd" if metric != "grievance_count" else "Blues"

    fig = go.Figure()
    fig.add_trace(
        go.Choroplethmapbox(
            geojson=mp_geo,
            locations=chor_df["district"],
            featureidkey="properties.district",
            z=chor_df[metric],
            colorscale=colorscale,
            marker_opacity=0.45,
            marker_line_width=1.0,
            marker_line_color="#475569",
            colorbar=dict(
                title=METRIC_LABELS[metric],
                thickness=12,
                len=0.75,
                tickformat=".0%" if is_rate else ",",
            ),
            hovertemplate=(
                "<b>%{location} District</b><br>"
                f"{METRIC_LABELS[metric]}: "
                + ("%{z:.1%}" if is_rate else "%{z:,.0f}")
                + "<extra></extra>"
            ),
            name="District",
        )
    )

    max_cnt = max(1, int(df["grievance_count"].max()))
    marker_sizes = (df["grievance_count"] / max_cnt) * 24.0 + 7.0
    metric_fmt = df[metric].apply(lambda v: f"{v:.1%}" if is_rate else f"{int(v):,}")

    fig.add_trace(
        go.Scattermapbox(
            lat=df["lat"],
            lon=df["lon"],
            mode="markers",
            marker=dict(
                size=marker_sizes,
                color=df[metric],
                colorscale=colorscale,
                opacity=0.92,
                showscale=False,
            ),
            customdata=df[["district", "block_ward", "top_department", "top_issue", "grievance_count"]].assign(
                mval=metric_fmt
            ).values,
            hovertemplate=(
                "<b>%{customdata[1]}</b> (%{customdata[0]})<br>"
                "Grievances: %{customdata[4]:,}<br>"
                f"{METRIC_LABELS[metric]}: "
                "%{customdata[5]}<br>"
                "Top Dept: %{customdata[2]}<br>"
                "Top Issue: %{customdata[3]}<extra></extra>"
            ),
            name="Block / Ward",
        )
    )

    fig.update_layout(
        mapbox=dict(
            style="carto-darkmatter",
            center=dict(lat=23.5, lon=78.5),
            zoom=5.7,
            bounds=dict(west=73.5, east=83.2, south=20.6, north=27.1),
        ),
        uirevision="mp-locked-map",
        margin=dict(l=0, r=0, t=6, b=0),
        height=500,
        paper_bgcolor="#0B0F19",
        font=dict(color="#E5E7EB"),
        showlegend=False,
    )

    st.caption(
        f"Showing **{active_period}** | Click any MP district or block marker to drill down into blocks/wards."
    )
    event = st.plotly_chart(
        fig,
        use_container_width=True,
        on_select="rerun",
        selection_mode=("points",),
        key="mp_choropleth_map",
    )

    # Extract clicked district from Plotly selection event
    clicked_district: Optional[str] = selected_district_filter
    if event and isinstance(event, dict):
        pts = event.get("selection", {}).get("points", [])
        if pts:
            p0 = pts[0]
            if p0.get("location"):
                clicked_district = str(p0["location"])
            elif p0.get("customdata"):
                clicked_district = str(p0["customdata"][0])

    # Fallback / synced selector for easy drill-down on mobile or keyboard
    avail_districts = sorted(df["district"].unique().tolist())
    sel_col1, sel_col2 = st.columns([1.4, 2.6])
    idx = (avail_districts.index(clicked_district) + 1) if clicked_district in avail_districts else 0
    drill_choice = sel_col1.selectbox(
        "District Drill-Down" if lang == "en" else "ज़िला ब्लॉक विवरण",
        options=["All Districts"] + avail_districts,
        index=idx,
        key="mp_map_drill_select",
    )
    active_drill = None if drill_choice == "All Districts" else drill_choice

    if active_drill:
        sub_df = df[df["district"] == active_drill].sort_values(metric, ascending=False)
        st.markdown(f"#### Block / Ward Breakdown — **{active_drill}** ({active_period})")
        st.dataframe(
            sub_df[
                [
                    "block_ward",
                    "grievance_count",
                    "repeat_rate",
                    "reopen_rate",
                    "alert_count",
                    "top_department",
                    "top_issue",
                ]
            ].reset_index(drop=True),
            use_container_width=True,
        )
    return active_drill
