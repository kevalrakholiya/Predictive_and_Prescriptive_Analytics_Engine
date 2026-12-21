import numpy as np
import pytest

from analytics_engine.features import (
    CATEGORICAL_FEATURES,
    NUMERICAL_FEATURES,
    build_features,
    satisfaction_query,
)
from analytics_engine.model import train_satisfaction_model


def test_satisfaction_query_is_packaged():
    sql = satisfaction_query()
    assert sql.lstrip().startswith("--") or sql.lstrip().upper().startswith("SELECT")
    assert "FROM fact_customer_reviews" in sql
    assert not sql.endswith(";")


def test_build_features_shapes(satisfaction_df):
    fs = build_features(satisfaction_df)
    assert len(fs.X) == len(fs.y) == len(satisfaction_df)
    assert fs.feature_names == NUMERICAL_FEATURES + [f"{c}_encoded" for c in CATEGORICAL_FEATURES]
    assert not fs.X.isna().any().any()
    assert set(fs.y.unique()) <= {0, 1}
    assert fs.y.sum() == (satisfaction_df["review_score"] >= 4).sum()


def test_build_features_drops_rows_missing_key_fields(satisfaction_df):
    df = satisfaction_df.copy()
    df.loc[:9, "actual_delivery_days"] = np.nan
    df.loc[10:14, "freight_value"] = np.nan  # non-key: imputed, not dropped
    fs = build_features(df)
    assert len(fs.X) == len(df) - 10
    assert not fs.X["freight_value"].isna().any()


def test_build_features_rejects_missing_columns(satisfaction_df):
    with pytest.raises(KeyError, match="customer_region"):
        build_features(satisfaction_df.drop(columns=["customer_region"]))


def test_model_learns_delivery_signal(satisfaction_df):
    fs = build_features(satisfaction_df)
    result = train_satisfaction_model(fs.X, fs.y)
    m = result.metrics
    assert m["test_accuracy"] > 0.75  # synthetic labels are driven by delivery delay
    assert 0 <= m["cv_accuracy_std"] < 0.1
    assert m["n_test"] == 100
    top = result.feature_importance.iloc[0]["feature"]
    assert top in {"delivery_delay_days", "actual_delivery_days", "estimated_delivery_days"}


def test_training_is_reproducible(satisfaction_df):
    fs = build_features(satisfaction_df)
    a = train_satisfaction_model(fs.X, fs.y, random_state=1).metrics
    b = train_satisfaction_model(fs.X, fs.y, random_state=1).metrics
    assert a == b


def test_single_class_target_is_rejected(satisfaction_df):
    df = satisfaction_df.assign(review_score=5)
    fs = build_features(df)
    with pytest.raises(ValueError, match="single class"):
        train_satisfaction_model(fs.X, fs.y)
