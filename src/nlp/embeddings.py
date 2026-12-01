"""Multilingual text embedding backend with local transformer support and offline fallback."""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import normalize

from src.config import CACHE_DIR, get_settings


logger = logging.getLogger(__name__)


@dataclass
class EmbeddingResult:
    """Dense L2-normalized embeddings along with backend metadata."""

    vectors: np.ndarray
    backend_name: str
    dim: int


def _compute_corpus_cache_key(texts: Sequence[str], backend_tag: str) -> str:
    h = hashlib.sha256()
    h.update(backend_tag.encode("utf-8"))
    h.update(str(len(texts)).encode("utf-8"))
    for t in texts[:50]:
        h.update(t.encode("utf-8", errors="ignore"))
    if len(texts) > 50:
        for t in texts[-50:]:
            h.update(t.encode("utf-8", errors="ignore"))
    return h.hexdigest()[:16]


class MultilingualEmbedder:
    """Generates L2-normalized multilingual embeddings for Hindi, English, and Hinglish.

    Uses `intfloat/multilingual-e5-small` via sentence-transformers when available and
    not overridden by `use_fast_embeddings=True`; otherwise falls back cleanly to a
    deterministic multilingual word+char TF-IDF + TruncatedSVD embedder.
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        use_fast_fallback: Optional[bool] = None,
        fallback_dim: int = 128,
        cache_dir: Optional[Path] = None,
    ) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.embedding_model_name
        self.use_fast_fallback = (
            settings.use_fast_embeddings if use_fast_fallback is None else use_fast_fallback
        )
        self.fallback_dim = fallback_dim
        self.cache_dir = cache_dir or CACHE_DIR
        self._st_model = None
        self._fallback_union: Optional[FeatureUnion] = None
        self._svd: Optional[TruncatedSVD] = None
        self.backend_name: str = "uninitialized"

    def _try_load_sentence_transformer(self) -> bool:
        if self.use_fast_fallback:
            return False
        if self._st_model is not None:
            return True
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore

            self._st_model = SentenceTransformer(self.model_name)
            self.backend_name = f"sentence-transformers:{self.model_name}"
            return True
        except Exception as exc:  # pragma: no cover - depends on offline/optional pkg
            logger.info(
                "Falling back to local TF-IDF+SVD embedder (transformer unavailable: %s)",
                exc,
            )
            return False

    def _fit_transform_fallback(self, texts: Sequence[str]) -> np.ndarray:
        # Remove redaction tokens before embedding semantic content
        cleaned = [
            t.replace("[PHONE]", " ").replace("[AADHAAR]", " ").replace("[NAME]", " ").replace("[ADDRESS]", " ")
            for t in texts
        ]
        self._fallback_union = FeatureUnion(
            [
                (
                    "word",
                    TfidfVectorizer(
                        ngram_range=(1, 2),
                        max_features=8000,
                        sublinear_tf=True,
                    ),
                ),
                (
                    "char",
                    TfidfVectorizer(
                        analyzer="char_wb",
                        ngram_range=(3, 5),
                        max_features=10000,
                        sublinear_tf=True,
                    ),
                ),
            ]
        )
        sparse_mat = self._fallback_union.fit_transform(cleaned)
        max_rank = min(sparse_mat.shape[0] - 1, sparse_mat.shape[1] - 1)
        if max_rank < 2:
            self.backend_name = "tfidf-dense"
            return normalize(sparse_mat.toarray(), norm="l2").astype(np.float32)
        n_components = min(self.fallback_dim, max_rank)
        self._svd = TruncatedSVD(n_components=n_components, random_state=42)
        dense = self._svd.fit_transform(sparse_mat)
        self.backend_name = f"tfidf-svd-{n_components}d"
        return normalize(dense, norm="l2").astype(np.float32)

    def _transform_fallback(self, texts: Sequence[str]) -> np.ndarray:
        if self._fallback_union is None:
            return self._fit_transform_fallback(texts)
        cleaned = [
            t.replace("[PHONE]", " ").replace("[AADHAAR]", " ").replace("[NAME]", " ").replace("[ADDRESS]", " ")
            for t in texts
        ]
        sparse_mat = self._fallback_union.transform(cleaned)
        if self._svd is None:
            return normalize(sparse_mat.toarray(), norm="l2").astype(np.float32)
        dense = self._svd.transform(sparse_mat)
        return normalize(dense, norm="l2").astype(np.float32)

    def encode(
        self,
        texts: Sequence[str],
        fit: bool = True,
        use_cache: bool = True,
        batch_size: int = 64,
    ) -> EmbeddingResult:
        """Encode normalized texts into L2-normalized dense embeddings."""
        if len(texts) == 0:
            return EmbeddingResult(vectors=np.zeros((0, self.fallback_dim), dtype=np.float32), backend_name="empty", dim=self.fallback_dim)

        if self._try_load_sentence_transformer():
            assert self._st_model is not None
            cache_key = _compute_corpus_cache_key(texts, self.backend_name)
            cache_path = self.cache_dir / f"emb_{cache_key}.npy"
            if use_cache and cache_path.exists():
                vecs = np.load(cache_path)
                return EmbeddingResult(vectors=vecs, backend_name=self.backend_name, dim=int(vecs.shape[1]))

            prefixed = [f"passage: {t}" for t in texts]
            vecs = self._st_model.encode(
                prefixed,
                batch_size=batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            vecs = np.asarray(vecs, dtype=np.float32)
            if use_cache:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                np.save(cache_path, vecs)
            return EmbeddingResult(vectors=vecs, backend_name=self.backend_name, dim=int(vecs.shape[1]))

        # Local deterministic fallback
        if fit or self._fallback_union is None:
            vecs = self._fit_transform_fallback(texts)
        else:
            vecs = self._transform_fallback(texts)
        return EmbeddingResult(vectors=vecs, backend_name=self.backend_name, dim=int(vecs.shape[1]))
