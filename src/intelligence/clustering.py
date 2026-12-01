"""Spatio-temporal and semantic root-cause clustering using HDBSCAN."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from sklearn.cluster import HDBSCAN
from sklearn.feature_extraction.text import TfidfVectorizer

from src.data.taxonomy import SLA_BY_SUBCATEGORY
from src.intelligence.root_cause import classify_cluster_root_cause


_STOPWORDS = frozenset(
    {
        "phone",
        "aadhaar",
        "name",
        "address",
        "hai",
        "hain",
        "nahi",
        "nhi",
        "aur",
        "par",
        "mein",
        "se",
        "ka",
        "ki",
        "ke",
        "ko",
        "ho",
        "raha",
        "rahi",
        "gaya",
        "gayi",
        "din",
        "days",
        "the",
        "and",
        "for",
        "with",
        "from",
        "are",
        "not",
        "this",
        "that",
        "been",
        "has",
        "have",
        "still",
        "भी",
        "है",
        "हैं",
        "से",
        "को",
        "का",
        "की",
        "के",
        "में",
        "पर",
        "और",
        "नहीं",
        "दिनों",
        "दिन",
        "गया",
        "गई",
        "रहा",
        "रही",
    }
)


@dataclass(frozen=True)
class ClusterInputItem:
    """De-identified grievance record prepared for root-cause clustering."""

    id: str
    department: str
    district: str
    block_ward: str
    category: str
    sub_category: str
    created_at: datetime
    closed_at: Optional[datetime]
    status: str
    reopen_flag: bool
    repeat_flag: bool
    redacted_text: str
    normalized_text: str
    resolution_note: Optional[str]
    planted_pattern_id: Optional[str]


@dataclass(frozen=True)
class DetectedCluster:
    """Explainable root-cause cluster mapped to the 5-class taxonomy."""

    cluster_id: str
    department: str
    district: str
    block_ward: str
    category: str
    root_cause_type: str
    root_cause_confidence: float
    root_cause_reasoning: str
    top_terms: Tuple[str, ...]
    example_redacted_texts: Tuple[str, ...]
    grievance_ids: Tuple[str, ...]
    grievance_count: int
    repeat_rate: float
    reopen_rate: float
    sla_breach_rate: float
    closed_repeat_n_days_rate: float
    trend_slope: float
    window_start: datetime
    window_end: datetime
    planted_pattern_id: Optional[str]


def _extract_top_terms(texts: Sequence[str], top_k: int = 6) -> Tuple[str, ...]:
    if not texts:
        return ()
    cleaned = [
        t.replace("[PHONE]", " ").replace("[AADHAAR]", " ").replace("[NAME]", " ").replace("[ADDRESS]", " ")
        for t in texts
    ]
    vec = TfidfVectorizer(
        ngram_range=(1, 2),
        token_pattern=r"(?u)\b[\w\u0900-\u097F]{3,}\b",
        max_features=300,
    )
    try:
        mat = vec.fit_transform(cleaned)
    except ValueError:
        return ()
    scores = np.asarray(mat.mean(axis=0)).ravel()
    vocab = vec.get_feature_names_out()
    ranked = sorted(zip(vocab, scores), key=lambda x: x[1], reverse=True)
    terms: List[str] = []
    for term, _ in ranked:
        tokens = term.split()
        if any(tok in _STOPWORDS for tok in tokens):
            continue
        terms.append(term)
        if len(terms) >= top_k:
            break
    return tuple(terms)


def _compute_weekly_trend_slope(timestamps: Sequence[datetime]) -> float:
    if len(timestamps) < 3:
        return 0.0
    t0 = min(timestamps).timestamp()
    weeks = [int((ts.timestamp() - t0) // (7 * 86400)) for ts in timestamps]
    max_w = max(weeks)
    if max_w == 0:
        return float(len(timestamps))
    counts = [0] * (max_w + 1)
    for w in weeks:
        counts[w] += 1
    x = np.arange(len(counts), dtype=np.float64)
    y = np.asarray(counts, dtype=np.float64)
    slope = float(np.polyfit(x, y, 1)[0])
    return round(slope, 3)


def _compute_sla_and_closed_repeat(
    group_items: Sequence[ClusterInputItem],
    repeat_window_days: int = 14,
) -> Tuple[float, float, float]:
    sla_breaches = 0
    closed_total = 0
    closed_with_repeat = 0
    close_durations: List[float] = []
    window_sec = float(repeat_window_days * 86400)

    # Check if another complaint in same sub_category arrives within N days after closure
    by_sub: Dict[str, List[datetime]] = defaultdict(list)
    for it in group_items:
        by_sub[it.sub_category].append(it.created_at)
    for sub in by_sub:
        by_sub[sub].sort()

    for it in group_items:
        sla_days = SLA_BY_SUBCATEGORY.get(it.sub_category, 7)
        if it.closed_at is not None:
            closed_total += 1
            duration_days = (it.closed_at - it.created_at).total_seconds() / 86400.0
            close_durations.append(max(0.0, duration_days))
            if duration_days > sla_days:
                sla_breaches += 1
            sub_dates = by_sub[it.sub_category]
            closed_ts = it.closed_at.timestamp()
            has_followup = any(
                0 < (dt.timestamp() - closed_ts) <= window_sec for dt in sub_dates
            )
            if has_followup and (it.repeat_flag or it.reopen_flag):
                closed_with_repeat += 1
        elif it.status in ("Open", "In Progress"):
            # Treat open tickets already past SLA relative to latest cluster date as SLA breach
            latest = max(x.created_at for x in group_items)
            if (latest - it.created_at).total_seconds() / 86400.0 > sla_days:
                sla_breaches += 1

    sla_breach_rate = round(sla_breaches / max(1, len(group_items)), 4)
    closed_repeat_rate = round(closed_with_repeat / max(1, closed_total), 4)
    median_close = float(np.median(close_durations)) if close_durations else 99.0
    return sla_breach_rate, closed_repeat_rate, median_close


def build_root_cause_clusters(
    items: Sequence[ClusterInputItem],
    embeddings: np.ndarray,
    min_cluster_size: int = 15,
    repeat_window_days: int = 14,
) -> Tuple[List[DetectedCluster], Dict[str, str]]:
    """Cluster grievances by department + location + time + semantics using HDBSCAN."""
    if len(items) != len(embeddings):
        raise ValueError("items and embeddings must have identical length.")
    if len(items) == 0:
        return [], {}

    buckets: Dict[Tuple[str, str, str], List[int]] = defaultdict(list)
    for idx, item in enumerate(items):
        buckets[(item.department, item.district, item.block_ward)].append(idx)

    candidate_clusters: List[List[int]] = []
    for indices in buckets.values():
        if len(indices) < min_cluster_size:
            continue

        block_embs = embeddings[indices]
        times = np.asarray(
            [items[i].created_at.timestamp() for i in indices], dtype=np.float32
        )
        t_days = (times - times.min()) / 86400.0
        t_scaled = (t_days / 60.0).reshape(-1, 1) * 0.20
        features = np.hstack([block_embs, t_scaled])

        clusterer = HDBSCAN(
            min_cluster_size=min_cluster_size,
            min_samples=max(4, min_cluster_size // 3),
            copy=True,
        )
        labels = clusterer.fit_predict(features)

        grouped: Dict[int, List[int]] = defaultdict(list)
        for local_pos, lbl in enumerate(labels):
            if lbl >= 0:
                grouped[int(lbl)].append(indices[local_pos])

        for comp in grouped.values():
            if len(comp) < min_cluster_size:
                continue
            rep_rate = sum(1 for i in comp if items[i].repeat_flag) / len(comp)
            if rep_rate >= 0.20 or len(comp) >= 30:
                candidate_clusters.append(comp)

    candidate_clusters.sort(key=lambda c: len(c), reverse=True)

    clusters: List[DetectedCluster] = []
    grievance_to_cluster: Dict[str, str] = {}

    for seq, comp in enumerate(candidate_clusters, start=1):
        cid = f"CLU-{seq:05d}"
        comp_items = [items[i] for i in comp]
        for it in comp_items:
            grievance_to_cluster[it.id] = cid

        n = len(comp_items)
        repeat_rate = round(sum(1 for it in comp_items if it.repeat_flag) / n, 4)
        reopen_rate = round(sum(1 for it in comp_items if it.reopen_flag) / n, 4)
        sla_breach_rate, closed_repeat_rate, median_close_days = _compute_sla_and_closed_repeat(
            comp_items, repeat_window_days=repeat_window_days
        )
        top_terms = _extract_top_terms([it.normalized_text for it in comp_items], top_k=6)

        # Pick up to 3 distinct redacted example complaints
        seen_samples: set[str] = set()
        examples: List[str] = []
        for it in comp_items:
            snippet = it.redacted_text.strip()
            if snippet not in seen_samples:
                seen_samples.add(snippet)
                examples.append(snippet)
            if len(examples) >= 3:
                break

        notes = [it.resolution_note for it in comp_items if it.resolution_note]
        rc = classify_cluster_root_cause(
            top_terms=top_terms,
            sample_texts=examples,
            resolution_notes=notes,
            reopen_rate=reopen_rate,
            repeat_rate=repeat_rate,
            sla_breach_rate=sla_breach_rate,
            closed_repeat_n_days_rate=closed_repeat_rate,
            median_close_days=median_close_days,
        )

        dom_category = Counter(it.category for it in comp_items).most_common(1)[0][0]
        pat_counts = Counter(
            it.planted_pattern_id for it in comp_items if it.planted_pattern_id
        )
        planted_id: Optional[str] = None
        if pat_counts:
            top_pat, top_pat_n = pat_counts.most_common(1)[0]
            if top_pat_n / n >= 0.40:
                planted_id = top_pat

        timestamps = [it.created_at for it in comp_items]
        clusters.append(
            DetectedCluster(
                cluster_id=cid,
                department=comp_items[0].department,
                district=comp_items[0].district,
                block_ward=comp_items[0].block_ward,
                category=dom_category,
                root_cause_type=rc.root_cause_type,
                root_cause_confidence=rc.confidence,
                root_cause_reasoning=rc.reasoning,
                top_terms=top_terms,
                example_redacted_texts=tuple(examples),
                grievance_ids=tuple(it.id for it in comp_items),
                grievance_count=n,
                repeat_rate=repeat_rate,
                reopen_rate=reopen_rate,
                sla_breach_rate=sla_breach_rate,
                closed_repeat_n_days_rate=closed_repeat_rate,
                trend_slope=_compute_weekly_trend_slope(timestamps),
                window_start=min(timestamps),
                window_end=max(timestamps),
                planted_pattern_id=planted_id,
            )
        )

    return clusters, grievance_to_cluster
