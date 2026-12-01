"""Unit tests for multilingual preprocessing, embeddings, and taxonomy classification."""

from __future__ import annotations

import unittest

import numpy as np

from src.data.synthetic_generator import generate_synthetic_grievances
from src.nlp.classifier import TaxonomyClassifier
from src.nlp.embeddings import MultilingualEmbedder
from src.nlp.preprocess import detect_language, normalize_text, preprocess_text


class TestMultilingualPreprocess(unittest.TestCase):
    """Verify Hindi, English, and Hinglish detection and normalization."""

    def test_language_detection(self) -> None:
        self.assertEqual(detect_language("हमारे क्षेत्र का हैंडपंप खराब पड़ा है।"), "hi")
        self.assertEqual(detect_language("Public handpump is broken in our village."), "en")
        self.assertEqual(
            detect_language("Hamare area ka handpump 5 din se kharab hai, paani nahi aa raha."),
            "hinglish",
        )

    def test_normalization_preserves_tokens_and_canonicalizes_hinglish(self) -> None:
        raw = "Paani ki pipeline toot gayi [PHONE] ९८ दिन से, bijlee bhi nhi hai!"
        res = preprocess_text(raw)
        self.assertEqual(res.language, "hinglish")
        self.assertIn("[PHONE]", res.normalized_text)
        self.assertIn("pani", res.normalized_text)
        self.assertIn("bijli", res.normalized_text)
        self.assertIn("nahi", res.normalized_text)
        self.assertIn("98", res.normalized_text)

    def test_normalize_empty(self) -> None:
        self.assertEqual(normalize_text(""), "")


class TestEmbeddingsAndClassifier(unittest.TestCase):
    """Verify L2-normalized embeddings and held-out classification macro F1."""

    def test_fallback_embeddings_shape_and_norm(self) -> None:
        texts = [
            "broken handpump no drinking water",
            "हैंडपंप खराब है पानी नहीं आ रहा",
            "transformer burnt power outage",
            "ration ekyc portal error",
        ]
        embedder = MultilingualEmbedder(use_fast_fallback=True, fallback_dim=16)
        res = embedder.encode(texts, fit=True, use_cache=False)
        self.assertEqual(res.vectors.shape[0], 4)
        self.assertTrue(res.backend_name.startswith("tfidf-svd"))
        norms = np.linalg.norm(res.vectors, axis=1)
        np.testing.assert_allclose(norms, np.ones(4), atol=1e-4)

    def test_classification_macro_f1_on_synthetic_sample(self) -> None:
        records = generate_synthetic_grievances(total_count=2000, seed=42)
        norm_texts = [preprocess_text(r.redacted_text).normalized_text for r in records]
        sub_cats = [r.sub_category for r in records]

        embedder = MultilingualEmbedder(use_fast_fallback=True, fallback_dim=64)
        emb = embedder.encode(norm_texts, fit=True, use_cache=False)

        clf = TaxonomyClassifier(random_state=42)
        metrics, pred_cat, pred_sub, conf = clf.evaluate_and_fit(
            norm_texts, emb.vectors, sub_cats, test_size=0.2
        )
        self.assertEqual(len(pred_cat), 2000)
        self.assertEqual(len(pred_sub), 2000)
        self.assertEqual(len(conf), 2000)
        self.assertGreaterEqual(metrics.sub_category_macro_f1, 0.85)
        self.assertGreaterEqual(metrics.category_macro_f1, 0.85)


if __name__ == "__main__":
    unittest.main()
