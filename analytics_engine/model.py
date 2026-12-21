"""Train and evaluate the customer satisfaction decision tree.

Same model as ``Analytics/predictive_analysis.ipynb`` (balanced decision tree,
90/10 stratified split, stratified k-fold cross-validation), packaged as a
function with a fixed random seed so results are reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.tree import DecisionTreeClassifier

DEFAULT_PARAMS = {
    "max_depth": 6,
    "min_samples_split": 50,
    "min_samples_leaf": 25,
    "class_weight": "balanced",
}


@dataclass
class TrainingResult:
    model: DecisionTreeClassifier
    metrics: dict[str, float]
    feature_importance: pd.DataFrame
    params: dict = field(default_factory=dict)


def _scores(y_true, y_pred, prefix: str) -> dict[str, float]:
    return {
        f"{prefix}_accuracy": accuracy_score(y_true, y_pred),
        f"{prefix}_precision": precision_score(y_true, y_pred, zero_division=0),
        f"{prefix}_recall": recall_score(y_true, y_pred, zero_division=0),
        f"{prefix}_f1": f1_score(y_true, y_pred, zero_division=0),
    }


def train_satisfaction_model(
    X: pd.DataFrame,
    y: pd.Series,
    *,
    test_size: float = 0.10,
    cv_folds: int = 5,
    random_state: int = 42,
    **params,
) -> TrainingResult:
    """Fit the decision tree and report train, test and cross-validated scores."""
    if y.nunique() < 2:
        raise ValueError("target has a single class; cannot train a classifier")

    model_params = {**DEFAULT_PARAMS, **params, "random_state": random_state}
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state, stratify=y
    )
    model = DecisionTreeClassifier(**model_params).fit(X_train, y_train)

    metrics = {
        **_scores(y_train, model.predict(X_train), "train"),
        **_scores(y_test, model.predict(X_test), "test"),
    }
    metrics["overfitting_gap"] = metrics["train_accuracy"] - metrics["test_accuracy"]

    cv = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=random_state)
    cv_scores = cross_val_score(
        DecisionTreeClassifier(**model_params), X, y, cv=cv, scoring="accuracy"
    )
    metrics["cv_accuracy_mean"] = float(cv_scores.mean())
    metrics["cv_accuracy_std"] = float(cv_scores.std())
    metrics["n_train"] = len(X_train)
    metrics["n_test"] = len(X_test)

    importance = (
        pd.DataFrame({"feature": X.columns, "importance": model.feature_importances_})
        .sort_values("importance", ascending=False)
        .reset_index(drop=True)
    )
    return TrainingResult(model, metrics, importance, model_params)
