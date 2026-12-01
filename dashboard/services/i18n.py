"""English and Hindi (Devanagari) UI localization and bilingual cluster summaries."""

from __future__ import annotations

from typing import Any, Dict


TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "en": {
        "app_title": "Nagrilens MP — CM Helpline 181 Intelligence",
        "app_subtitle": "Decision Support for Root-Cause Diagnosis & Repeat-Complaint Prevention",
        "synthetic_badge": "Demo data - synthetic (20,000 de-identified records)",
        "shadow_banner": "SHADOW MODE: System only recommends, no automated action. Aggregated locations only (zero individual PII).",
        "nav_overview": "Overview & MP Map",
        "nav_hotspots": "Hotspots & Priority",
        "nav_clusters": "Root-Cause Clusters",
        "nav_alerts": "Alerts & Forecast",
        "nav_interventions": "Interventions",
        "nav_impact": "Impact (DiD)",
        "nav_quality": "Resolution Quality",
        "nav_governance": "Governance & Audit",
        "role_label": "Officer Role View",
        "lang_label": "Language / भाषा",
        "search_placeholder": "e.g. Indore water supply repeat complaints",
        "search_label": "Smart Query Search",
        "kpi_total": "Total Grievances",
        "kpi_repeat": "Repeat Rate",
        "kpi_reopen": "Reopen Rate",
        "kpi_close_sla": "Avg Close vs. SLA",
        "kpi_alerts": "Active Alerts",
        "kpi_closed_pct": "Actions Closed %",
        "human_review": "Human review required",
        "rc_infrastructure_fault": "Infrastructure Fault",
        "rc_closure_without_resolution": "Closure Without Resolution",
        "rc_resource_gap": "Resource / Staffing Gap",
        "rc_process_failure": "Process / Portal Failure",
        "rc_coordination_gap": "Inter-Dept Coordination Gap",
        "no_data": "No aggregated records match the active role or search filters.",
    },
    "hi": {
        "app_title": "नागरीलेंस म.प्र. — सीएम हेल्पलाइन 181 इंटेलिजेंस",
        "app_subtitle": "मूल कारण पहचान और दोहराई जाने वाली शिकायतों की रोकथाम हेतु निर्णय-सहायता प्रणाली",
        "synthetic_badge": "डेमो डेटा - सिंथेटिक (20,000 अनाम शिकायतें)",
        "shadow_banner": "शैडो मोड सक्रिय: सिस्टम केवल सुझाव देता है, कोई स्वचालित कार्रवाई नहीं। केवल ब्लॉक/वार्ड स्तर का डेटा।",
        "nav_overview": "सारांश एवं म.प्र. मानचित्र",
        "nav_hotspots": "हॉटस्पॉट और प्राथमिकता",
        "nav_clusters": "मूल-कारण क्लस्टर",
        "nav_alerts": "अलर्ट और पूर्वानुमान",
        "nav_interventions": "सुधारात्मक हस्तक्षेप",
        "nav_impact": "प्रभाव विश्लेषण (DiD)",
        "nav_quality": "निराकरण गुणवत्ता",
        "nav_governance": "शासन एवं ऑडिट लॉग",
        "role_label": "अधिकारी भूमिका दृश्य",
        "lang_label": "भाषा / Language",
        "search_placeholder": "जैसे: Indore water supply repeat complaints",
        "search_label": "स्मार्ट खोज (प्राकृतिक भाषा)",
        "kpi_total": "कुल शिकायतें",
        "kpi_repeat": "दोहराव दर (Repeat)",
        "kpi_reopen": "पुनः खुलने की दर",
        "kpi_close_sla": "औसत निराकरण बनाम SLA",
        "kpi_alerts": "सक्रिय अलर्ट",
        "kpi_closed_pct": "पूर्ण कार्रवाई %",
        "human_review": "मानव समीक्षा आवश्यक",
        "rc_infrastructure_fault": "बुनियादी ढांचा खराबी",
        "rc_closure_without_resolution": "बिना समाधान बंद (फर्जी क्लोजर)",
        "rc_resource_gap": "संसाधन / स्टाफ की कमी",
        "rc_process_failure": "प्रक्रिया / पोर्टल त्रुटि",
        "rc_coordination_gap": "अंतर-विभागीय समन्वय कमी",
        "no_data": "चयनित भूमिका या फ़िल्टर के लिए कोई समेकित डेटा उपलब्ध नहीं है।",
    },
}


def t(key: str, lang: str = "en") -> str:
    """Lookup localized UI text for English ('en') or Hindi ('hi')."""
    table = TRANSLATIONS.get(lang, TRANSLATIONS["en"])
    return table.get(key, TRANSLATIONS["en"].get(key, key))


def rc_label(root_cause_type: str, lang: str = "en") -> str:
    """Return localized display label for a root-cause taxonomy key."""
    return t(f"rc_{root_cause_type}", lang)


def format_cluster_summary(cluster: Dict[str, Any], lang: str = "en") -> str:
    """Generate an explainable bilingual summary for a root-cause cluster."""
    terms = ", ".join(cluster.get("top_terms", [])[:4]) or "N/A"
    rc_name = rc_label(str(cluster.get("root_cause_type", "")), lang)
    cnt = cluster.get("grievance_count", 0)
    rep = float(cluster.get("repeat_rate", 0.0))
    reo = float(cluster.get("reopen_rate", 0.0))
    sla = float(cluster.get("sla_breach_rate", 0.0))
    blk = cluster.get("block_ward", "")
    dist = cluster.get("district", "")
    dept = cluster.get("department", "")

    if lang == "hi":
        return (
            f"{dist} के {blk} ({dept}) में **{cnt} शिकायतों** का क्लस्टर पाया गया है। "
            f"संभावित मूल कारण: **{rc_name}** (दोहराव दर {rep:.0%}, पुनः खुलने की दर {reo:.0%}, "
            f"SLA उल्लंघन {sla:.0%})। प्रमुख शब्द: {terms}।"
        )
    return (
        f"Cluster of **{cnt} complaints** detected in {blk}, {dist} ({dept}). "
        f"Likely root cause: **{rc_name}** (repeat rate {rep:.0%}, reopen rate {reo:.0%}, "
        f"SLA breach {sla:.0%}). Key terms: {terms}."
    )
