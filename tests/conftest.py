import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def satisfaction_df() -> pd.DataFrame:
    """Synthetic rows shaped like the satisfaction feature query.

    Late deliveries get lower review scores, so a model has real signal to learn.
    """
    rng = np.random.default_rng(7)
    n = 1_000
    regions = ["Southeast", "South", "Northeast", "North", "Center-West"]
    estimated = rng.integers(5, 30, n)
    actual = rng.integers(2, 40, n)
    delay = actual - estimated
    on_time = delay <= 0
    score = np.where(on_time, rng.integers(4, 6, n), rng.integers(1, 5, n))
    items = rng.integers(1, 5, n)
    value = rng.uniform(20, 500, n).round(2)
    freight = rng.uniform(5, 60, n).round(2)
    return pd.DataFrame(
        {
            "review_key": np.arange(n),
            "order_id": [f"order_{i}" for i in range(n)],
            "review_score": score,
            "customer_region": rng.choice(regions, n),
            "seller_region": rng.choice(regions, n),
            "shipping_distance": rng.choice(["Same State", "Same Region", "Different Region"], n),
            "freight_category": rng.choice(["Low Freight", "Normal Freight", "High Freight"], n),
            "order_complexity": np.where(
                items == 1, "Simple", np.where(items <= 3, "Medium", "Complex")
            ),
            "product_size_category": rng.choice(["Small", "Medium", "Large", "XLarge"], n),
            "estimated_delivery_days": estimated,
            "actual_delivery_days": actual,
            "delivery_delay_days": delay,
            "is_on_time": on_time,
            "total_order_value": value,
            "freight_value": freight,
            "item_count": items,
            "product_weight_grams": rng.integers(100, 9000, n),
        }
    )
