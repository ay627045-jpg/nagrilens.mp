"""Duplicate and near-duplicate grievance detection and issue thread linking."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np


@dataclass(frozen=True)
class ThreadInputItem:
    """Minimal de-identified record required for duplicate thread linking."""

    id: str
    department: str
    district: str
    block_ward: str
    category: str
    created_at: datetime
    repeat_flag: bool
    redacted_text: str


@dataclass(frozen=True)
class LinkedIssueThread:
    """Detected issue thread grouping 2+ duplicate/near-duplicate grievances."""

    thread_id: str
    department: str
    district: str
    block_ward: str
    category: str
    representative_text: str
    grievance_ids: Tuple[str, ...]
    grievance_count: int
    repeat_count: int
    first_seen_at: datetime
    last_seen_at: datetime


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def link_duplicate_threads(
    items: Sequence[ThreadInputItem],
    embeddings: np.ndarray,
    similarity_threshold: float = 0.82,
    time_window_days: int = 14,
    min_thread_size: int = 2,
) -> Tuple[List[LinkedIssueThread], Dict[str, str]]:
    """Link duplicate/near-duplicate grievances into issue threads.

    Two grievances link if they share `(department, district, block_ward)`, occur within
    `time_window_days` of each other, and have cosine similarity >= `similarity_threshold`.

    Returns:
        threads: List of LinkedIssueThread with size >= `min_thread_size`.
        grievance_to_thread: Mapping from grievance ID to assigned `thread_id`.
    """
    if len(items) != len(embeddings):
        raise ValueError("items and embeddings must have identical length.")
    if len(items) == 0:
        return [], {}

    buckets: Dict[Tuple[str, str, str], List[int]] = defaultdict(list)
    for idx, item in enumerate(items):
        buckets[(item.department, item.district, item.block_ward)].append(idx)

    window_seconds = float(time_window_days * 86400)
    raw_groups: List[List[int]] = []

    for indices in buckets.values():
        if len(indices) < min_thread_size:
            continue
        indices_sorted = sorted(indices, key=lambda i: items[i].created_at)
        n = len(indices_sorted)
        block_embs = embeddings[indices_sorted]
        sim_matrix = block_embs @ block_embs.T
        timestamps = [items[i].created_at.timestamp() for i in indices_sorted]

        uf = _UnionFind(n)
        for i in range(n):
            t_i = timestamps[i]
            for j in range(i + 1, n):
                if timestamps[j] - t_i > window_seconds:
                    break
                if float(sim_matrix[i, j]) >= similarity_threshold:
                    uf.union(i, j)

        components: Dict[int, List[int]] = defaultdict(list)
        for local_i, global_idx in enumerate(indices_sorted):
            components[uf.find(local_i)].append(global_idx)

        for comp in components.values():
            if len(comp) >= min_thread_size:
                raw_groups.append(comp)

    # Sort deterministically by earliest timestamp then first grievance ID
    raw_groups.sort(key=lambda g: (items[g[0]].created_at, items[g[0]].id))

    threads: List[LinkedIssueThread] = []
    grievance_to_thread: Dict[str, str] = {}

    for seq, group_indices in enumerate(raw_groups, start=1):
        thread_id = f"THR-{seq:06d}"
        group_items = [items[i] for i in group_indices]
        group_embs = embeddings[group_indices]

        # Representative complaint: closest to group centroid
        centroid = group_embs.mean(axis=0)
        norm = float(np.linalg.norm(centroid))
        if norm > 0:
            centroid = centroid / norm
        rep_pos = int(np.argmax(group_embs @ centroid))

        g_ids = tuple(it.id for it in group_items)
        for gid in g_ids:
            grievance_to_thread[gid] = thread_id

        threads.append(
            LinkedIssueThread(
                thread_id=thread_id,
                department=group_items[0].department,
                district=group_items[0].district,
                block_ward=group_items[0].block_ward,
                category=group_items[0].category,
                representative_text=group_items[rep_pos].redacted_text,
                grievance_ids=g_ids,
                grievance_count=len(group_items),
                repeat_count=sum(1 for it in group_items if it.repeat_flag),
                first_seen_at=min(it.created_at for it in group_items),
                last_seen_at=max(it.created_at for it in group_items),
            )
        )

    return threads, grievance_to_thread
