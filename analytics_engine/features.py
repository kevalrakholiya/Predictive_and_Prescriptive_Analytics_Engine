"""Feature engineering for the customer satisfaction model.

Mirrors the "Feature engineering" step of ``Analytics/predictive_analysis.ipynb``:
reviews scored 4-5 are *high satisfaction*, 1-3 are *low satisfaction*, and the
model uses delivery, order-value and geography features.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources

import pandas as pd
from sklearn.preprocessing import LabelEncoder

CATEGORICAL_FEATURES = [
    "customer_region",
    "seller_region",
    "shipping_distance",
    "freight_category",
    "order_complexity",
    "product_size_category",
]

NUMERICAL_FEATURES = [
    "estimated_delivery_days",
    "actual_delivery_days",
    "delivery_delay_days",
    "total_order_value",
    "freight_value",
    "item_count",
    "product_weight_grams",
]

TARGET = "high_satisfaction"


def satisfaction_query() -> str:
    """The review-level feature query (``analytics_engine/sql/satisfaction_features.sql``)."""
    sql = resources.files("analytics_engine").joinpath("sql/satisfaction_features.sql")
    return sql.read_text(encoding="utf-8").strip().rstrip(";")


@dataclass
class FeatureSet:
    X: pd.DataFrame
    y: pd.Series
    encoders: dict[str, LabelEncoder]

    @property
    def feature_names(self) -> list[str]:
        return list(self.X.columns)


def add_target(df: pd.DataFrame) -> pd.DataFrame:
    """Add the binary ``high_satisfaction`` target (review_score >= 4)."""
    out = df.copy()
    out[TARGET] = (out["review_score"] >= 4).astype(int)
    return out


def build_features(df: pd.DataFrame) -> FeatureSet:
    """Turn the raw satisfaction query result into a model-ready matrix."""
    missing = [
        c for c in ["review_score", *CATEGORICAL_FEATURES, *NUMERICAL_FEATURES] if c not in df
    ]
    if missing:
        raise KeyError(f"satisfaction data is missing columns: {missing}")

    model_df = add_target(df)
    model_df = model_df.dropna(subset=["review_score", "actual_delivery_days", "total_order_value"])
    if model_df.empty:
        raise ValueError("no rows left after dropping records with missing key fields")

    encoders: dict[str, LabelEncoder] = {}
    encoded = {}
    for feature in CATEGORICAL_FEATURES:
        encoder = LabelEncoder()
        encoded[f"{feature}_encoded"] = encoder.fit_transform(model_df[feature].astype(str))
        encoders[feature] = encoder

    X = pd.concat(
        [
            model_df[NUMERICAL_FEATURES].astype(float).reset_index(drop=True),
            pd.DataFrame(encoded),
        ],
        axis=1,
    )
    X = X.fillna(X.median(numeric_only=True))
    y = model_df[TARGET].reset_index(drop=True)
    return FeatureSet(X=X, y=y, encoders=encoders)
