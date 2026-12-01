"""Taxonomy classification baseline (category & sub-category) with macro F1 evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import train_test_split

from src.data.taxonomy import SUBCATEGORY_SPECS


SUBCATEGORY_TO_DEPT: Dict[str, str] = {s.sub_category: s.department for s in SUBCATEGORY_SPECS}
SUBCATEGORY_TO_CAT: Dict[str, str] = {s.sub_category: s.category for s in SUBCATEGORY_SPECS}


@dataclass
class ClassificationMetrics:
    """Evaluation metrics for held-out taxonomy classification."""

    sub_category_macro_f1: float
    category_macro_f1: float
    train_size: int
    test_size: int
    per_sub_category_f1: Dict[str, float]
    report_text: str


class TaxonomyClassifier:
    """Baseline classifier combining multilingual embeddings and TF-IDF n-grams."""

    def __init__(self, random_state: int = 42) -> None:
        self.random_state = random_state
        self.tfidf = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=12000,
            sublinear_tf=True,
        )
        self.model = LogisticRegression(
            max_iter=600,
            C=2.0,
            class_weight="balanced",
            random_state=random_state,
        )
        self._is_fitted = False

    def _build_features(self, texts: Sequence[str], embeddings: np.ndarray, fit_tfidf: bool) -> object:
        tfidf_mat = self.tfidf.fit_transform(texts) if fit_tfidf else self.tfidf.transform(texts)
        return hstack([tfidf_mat, embeddings])

    def evaluate_and_fit(
        self,
        texts: Sequence[str],
        embeddings: np.ndarray,
        sub_categories: Sequence[str],
        test_size: float = 0.2,
    ) -> Tuple[ClassificationMetrics, List[str], List[str], np.ndarray]:
        """Evaluate on stratified train/test split, then fit on full corpus for downstream use.

        Returns:
            metrics: Held-out macro F1 and per-class scores.
            pred_categories: Out-of-sample/cross-fitted category predictions? Wait:
                predicts on full corpus after held-out evaluation; held-out metrics are
                strictly computed on the unseen test split.
            pred_sub_categories: Predicted sub-category per record.
            confidences: Top-class probability per record.
        """
        idx = np.arange(len(texts))
        train_idx, test_idx = train_test_split(
            idx,
            test_size=test_size,
            stratify=sub_categories,
            random_state=self.random_state,
        )

        train_texts = [texts[i] for i in train_idx]
        test_texts = [texts[i] for i in test_idx]
        y_train = [sub_categories[i] for i in train_idx]
        y_test = [sub_categories[i] for i in test_idx]

        eval_tfidf = TfidfVectorizer(ngram_range=(1, 2), max_features=12000, sublinear_tf=True)
        X_train = hstack([eval_tfidf.fit_transform(train_texts), embeddings[train_idx]])
        X_test = hstack([eval_tfidf.transform(test_texts), embeddings[test_idx]])

        eval_clf = LogisticRegression(
            max_iter=600,
            C=2.0,
            class_weight="balanced",
            random_state=self.random_state,
        )
        eval_clf.fit(X_train, y_train)
        y_pred_sub = eval_clf.predict(X_test)

        y_test_cat = [SUBCATEGORY_TO_CAT.get(s, "Unknown") for s in y_test]
        y_pred_cat = [SUBCATEGORY_TO_CAT.get(s, "Unknown") for s in y_pred_sub]

        sub_macro_f1 = float(f1_score(y_test, y_pred_sub, average="macro"))
        cat_macro_f1 = float(f1_score(y_test_cat, y_pred_cat, average="macro"))

        labels = sorted(set(y_test))
        per_class_scores = f1_score(y_test, y_pred_sub, labels=labels, average=None)
        per_class_dict = {lbl: round(float(sc), 4) for lbl, sc in zip(labels, per_class_scores)}
        report = classification_report(y_test, y_pred_sub, digits=3)

        metrics = ClassificationMetrics(
            sub_category_macro_f1=round(sub_macro_f1, 4),
            category_macro_f1=round(cat_macro_f1, 4),
            train_size=len(train_idx),
            test_size=len(test_idx),
            per_sub_category_f1=per_class_dict,
            report_text=report,
        )

        # Fit final baseline classifier on full dataset for downstream shadow inference
        X_full = self._build_features(texts, embeddings, fit_tfidf=True)
        self.model.fit(X_full, list(sub_categories))
        self._is_fitted = True

        probs = self.model.predict_proba(X_full)
        pred_sub_full = self.model.predict(X_full).tolist()
        pred_cat_full = [SUBCATEGORY_TO_CAT.get(s, "Unknown") for s in pred_sub_full]
        max_conf = probs.max(axis=1).astype(np.float32)

        return metrics, pred_cat_full, pred_sub_full, max_conf

    def predict(
        self,
        texts: Sequence[str],
        embeddings: np.ndarray,
    ) -> Tuple[List[str], List[str], np.ndarray]:
        """Predict category, sub-category, and confidence for unseen grievances."""
        if not self._is_fitted:
            raise RuntimeError("TaxonomyClassifier must be fitted before calling predict().")
        X = self._build_features(texts, embeddings, fit_tfidf=False)
        probs = self.model.predict_proba(X)
        pred_sub = self.model.predict(X).tolist()
        pred_cat = [SUBCATEGORY_TO_CAT.get(s, "Unknown") for s in pred_sub]
        return pred_cat, pred_sub, probs.max(axis=1).astype(np.float32)
