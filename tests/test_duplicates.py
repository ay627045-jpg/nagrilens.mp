"""Unit tests for duplicate/near-duplicate grievance detection and issue threading."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

from src.intelligence.duplicates import ThreadInputItem, link_duplicate_threads
from src.nlp.embeddings import MultilingualEmbedder
from src.nlp.preprocess import preprocess_text


class TestDuplicateDetection(unittest.TestCase):
    """Verify cosine + location + time-window issue threading."""

    def setUp(self) -> None:
        self.base = datetime(2026, 8, 1, 9, 0, tzinfo=timezone.utc)

    def _make_item(
        self,
        gid: str,
        text: str,
        day_offset: int,
        dept: str = "PHED",
        district: str = "Bhopal",
        block_ward: str = "Berasia Block",
        repeat_flag: bool = False,
    ) -> ThreadInputItem:
        return ThreadInputItem(
            id=gid,
            department=dept,
            district=district,
            block_ward=block_ward,
            category="Drinking Water Supply",
            created_at=self.base + timedelta(days=day_offset),
            repeat_flag=repeat_flag,
            redacted_text=text,
        )

    def test_links_near_duplicates_in_same_block_and_window(self) -> None:
        items = [
            self._make_item("G1", "Berasia main basti handpump cylinder broken again no drinking water", 0),
            self._make_item("G2", "Berasia main basti handpump cylinder broken again no drinking water!", 3, repeat_flag=True),
            self._make_item("G3", "Berasia main basti handpump cylinder broken again no drinking water supply", 6, repeat_flag=True),
            # Different block -> must NOT link
            self._make_item("G4", "Berasia main basti handpump cylinder broken again no drinking water", 2, block_ward="Phanda Block"),
            # Outside 14-day window -> must NOT link with G1/G2/G3
            self._make_item("G5", "Berasia main basti handpump cylinder broken again no drinking water", 35),
            # Completely different topic in same block & window -> must NOT link
            self._make_item("G6", "Sewage contaminated dirty foul smell tap water pipeline issue", 4),
        ]
        norms = [preprocess_text(i.redacted_text).normalized_text for i in items]
        emb = MultilingualEmbedder(use_fast_fallback=True, fallback_dim=16).encode(norms, use_cache=False)

        threads, mapping = link_duplicate_threads(
            items, emb.vectors, similarity_threshold=0.78, time_window_days=14
        )
        self.assertEqual(len(threads), 1)
        self.assertEqual(set(threads[0].grievance_ids), {"G1", "G2", "G3"})
        self.assertEqual(threads[0].repeat_count, 2)
        self.assertNotIn("G4", mapping)
        self.assertNotIn("G5", mapping)
        self.assertNotIn("G6", mapping)

    def test_different_department_never_links(self) -> None:
        items = [
            self._make_item("G1", "Pipeline trench open on road causing waterlogging", 1, dept="PHED"),
            self._make_item("G2", "Pipeline trench open on road causing waterlogging", 2, dept="PWD"),
        ]
        norms = [preprocess_text(i.redacted_text).normalized_text for i in items]
        emb = MultilingualEmbedder(use_fast_fallback=True, fallback_dim=8).encode(norms, use_cache=False)
        threads, mapping = link_duplicate_threads(items, emb.vectors, similarity_threshold=0.80)
        self.assertEqual(threads, [])
        self.assertEqual(mapping, {})


if __name__ == "__main__":
    unittest.main()
