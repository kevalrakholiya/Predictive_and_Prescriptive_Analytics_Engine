"""Integration tests against a real PostgreSQL warehouse.

They run when ``PG_TEST_URL`` points at a database where
``Database/schema_creation.sql`` and ``tests/fixtures/seed_synthetic.sql``
have been applied (CI does this; locally: ``make db-test``).
"""

import os
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from analytics_engine.cli import main
from analytics_engine.features import build_features, satisfaction_query
from analytics_engine.model import train_satisfaction_model
from analytics_engine.quality import run_checks, warehouse_checks

PG_URL = os.getenv("PG_TEST_URL")
ROOT = Path(__file__).resolve().parents[1]

pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not PG_URL, reason="PG_TEST_URL not set"),
]


@pytest.fixture(scope="module")
def conn():
    engine = create_engine(PG_URL)
    with engine.connect() as connection:
        yield connection


def split_statements(sql: str) -> list[str]:
    lines = [ln for ln in sql.splitlines() if not ln.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def test_seeded_warehouse_passes_quality_checks(conn):
    failed = [r for r in run_checks(conn, warehouse_checks()) if not r.passed]
    assert failed == []


def test_every_analytical_query_returns_rows(conn):
    queries = split_statements((ROOT / "Database" / "analytical_queries.sql").read_text())
    assert len(queries) == 10
    for i, query in enumerate(queries, start=1):
        rows = conn.execute(text(query)).fetchall()
        assert rows, f"analytical query {i} returned no rows"


def test_satisfaction_model_trains_on_warehouse(conn):
    df = pd.read_sql(text(satisfaction_query()), conn)
    assert len(df) > 100
    fs = build_features(df)
    result = train_satisfaction_model(fs.X, fs.y)
    assert 0 <= result.metrics["test_accuracy"] <= 1


def test_cli_check_exits_cleanly():
    assert main(["--db-url", PG_URL, "check"]) == 0
