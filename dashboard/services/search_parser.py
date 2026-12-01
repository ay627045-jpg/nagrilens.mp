"""Natural-language query parser converting officer queries into structured dashboard filters."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from src.data.taxonomy import DISTRICTS, SUBCATEGORY_SPECS


@dataclass(frozen=True)
class ParsedSearchQuery:
    """Structured filter state extracted from a free-text query."""

    raw_query: str
    district: Optional[str] = None
    department: Optional[str] = None
    category: Optional[str] = None
    root_cause_type: Optional[str] = None
    metric_focus: Optional[str] = None
    days_window: Optional[int] = None
    keywords: Tuple[str, ...] = ()
    matched_tags: Tuple[str, ...] = field(default_factory=tuple)


_DEPT_ALIASES: Dict[str, str] = {
    "phed": "PHED",
    "water": "PHED",
    "paani": "PHED",
    "pani": "PHED",
    "handpump": "PHED",
    "pipeline": "PHED",
    "nal jal": "PHED",
    "energy": "Energy (DISCOM)",
    "discom": "Energy (DISCOM)",
    "electricity": "Energy (DISCOM)",
    "power": "Energy (DISCOM)",
    "bijli": "Energy (DISCOM)",
    "transformer": "Energy (DISCOM)",
    "voltage": "Energy (DISCOM)",
    "meter": "Energy (DISCOM)",
    "urban": "Urban Development",
    "municipal": "Urban Development",
    "drain": "Urban Development",
    "nali": "Urban Development",
    "garbage": "Urban Development",
    "sanitation": "Urban Development",
    "streetlight": "Urban Development",
    "food": "Food & Civil Supplies",
    "ration": "Food & Civil Supplies",
    "pds": "Food & Civil Supplies",
    "ekyc": "Food & Civil Supplies",
    "revenue": "Revenue",
    "namantaran": "Revenue",
    "mutation": "Revenue",
    "certificate": "Revenue",
    "pwd": "PWD",
    "road": "PWD",
    "pothole": "PWD",
    "trench": "PWD",
    "health": "Health",
    "doctor": "Health",
    "phc": "Health",
    "medicine": "Health",
}

_CATEGORY_ALIASES: Dict[str, str] = {
    "water supply": "Drinking Water Supply",
    "drinking water": "Drinking Water Supply",
    "handpump": "Drinking Water Supply",
    "nal jal": "Rural Water Scheme",
    "power outage": "Power Outage",
    "transformer": "Power Outage",
    "voltage": "Power Outage",
    "bill": "Billing & Metering",
    "meter": "Billing & Metering",
    "drain": "Sanitation & Drainage",
    "garbage": "Sanitation & Drainage",
    "streetlight": "Street Lighting",
    "ration": "PDS & Ration",
    "ekyc": "PDS & Ration",
    "mutation": "Land & Certificates",
    "certificate": "Land & Certificates",
    "road": "Roads & Bridges",
    "pothole": "Roads & Bridges",
    "health": "Primary Healthcare",
    "doctor": "Primary Healthcare",
}

_ROOT_CAUSE_ALIASES: Dict[str, str] = {
    "fake closure": "closure_without_resolution",
    "without visit": "closure_without_resolution",
    "phone": "closure_without_resolution",
    "staff": "resource_gap",
    "lineman": "resource_gap",
    "vacant": "resource_gap",
    "portal": "process_failure",
    "ekyc": "process_failure",
    "coordination": "coordination_gap",
    "noc": "coordination_gap",
    "infrastructure": "infrastructure_fault",
    "broken": "infrastructure_fault",
}

_STOP_TOKENS = frozenset(
    {"complaints", "complaint", "issues", "issue", "in", "for", "of", "the", "last", "days", "show", "me"}
)


def parse_nl_query(query: str) -> ParsedSearchQuery:
    """Convert natural-language officer query into structured filters."""
    raw = (query or "").strip()
    if not raw:
        return ParsedSearchQuery(raw_query="")

    low = raw.lower()
    tags: List[str] = []

    district: Optional[str] = None
    for d in DISTRICTS:
        if re.search(rf"\b{re.escape(d.lower())}\b", low):
            district = d
            tags.append(f"District: {d}")
            break

    department: Optional[str] = None
    for alias in sorted(_DEPT_ALIASES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", low):
            department = _DEPT_ALIASES[alias]
            tags.append(f"Dept: {department}")
            break

    category: Optional[str] = None
    for alias in sorted(_CATEGORY_ALIASES, key=len, reverse=True):
        if alias in low:
            category = _CATEGORY_ALIASES[alias]
            if not department:
                for spec in SUBCATEGORY_SPECS:
                    if spec.category == category:
                        department = spec.department
                        tags.append(f"Dept: {department}")
                        break
            tags.append(f"Category: {category}")
            break

    root_cause_type: Optional[str] = None
    for alias, rc in _ROOT_CAUSE_ALIASES.items():
        if alias in low:
            root_cause_type = rc
            tags.append(f"Root Cause: {rc}")
            break

    metric_focus: Optional[str] = None
    if "reopen" in low:
        metric_focus = "reopen_rate"
        tags.append("Metric: reopen_rate")
    elif "repeat" in low or "recurring" in low:
        metric_focus = "repeat_rate"
        tags.append("Metric: repeat_rate")
    elif "alert" in low or "spike" in low:
        metric_focus = "alert_count"
        tags.append("Metric: alert_count")

    days_window: Optional[int] = None
    m_days = re.search(r"\b(?:last|past)\s+(\d{1,3})\s+days?\b", low)
    if m_days:
        days_window = int(m_days.group(1))
        tags.append(f"Window: {days_window}d")

    # Remaining informative keywords not consumed as district/stopword
    consumed = {district.lower()} if district else set()
    tokens = [
        tok
        for tok in re.findall(r"[a-z0-9\u0900-\u097F]+", low)
        if tok not in _STOP_TOKENS and tok not in consumed and not tok.isdigit()
    ]

    return ParsedSearchQuery(
        raw_query=raw,
        district=district,
        department=department,
        category=category,
        root_cause_type=root_cause_type,
        metric_focus=metric_focus,
        days_window=days_window,
        keywords=tuple(tokens[:6]),
        matched_tags=tuple(tags),
    )
