"""Data-quality checks for the Olist star schema.

Each check is a SQL query that counts *violating* rows, so a check passes
when the count is zero. The SQL is plain ANSI and runs on PostgreSQL (the
warehouse) as well as SQLite (used in the unit tests).

Typical use after an ETL run::

    from analytics_engine.db import get_engine
    from analytics_engine.quality import run_checks, warehouse_checks

    with get_engine().connect() as conn:
        results = run_checks(conn, warehouse_checks())
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import Connection, text


@dataclass(frozen=True)
class Check:
    """A named query returning the number of violating rows."""

    name: str
    category: str
    sql: str
    threshold: int = 0  # pass when violations <= threshold


@dataclass(frozen=True)
class CheckResult:
    name: str
    category: str
    violations: int
    passed: bool


# ---------------------------------------------------------------------------
# Check builders
# ---------------------------------------------------------------------------


def min_row_count(table: str, minimum: int = 1) -> Check:
    """Fail when ``table`` has fewer than ``minimum`` rows."""
    return Check(
        name=f"{table} has at least {minimum} row(s)",
        category="row_count",
        sql=f"SELECT CASE WHEN COUNT(*) >= {minimum} THEN 0 ELSE 1 END FROM {table}",
    )


def orphaned_foreign_keys(fact: str, fk: str, dim: str, dim_key: str) -> Check:
    """Count fact rows whose (non-null) foreign key has no matching dimension row."""
    return Check(
        name=f"{fact}.{fk} -> {dim}.{dim_key}",
        category="referential_integrity",
        sql=(
            f"SELECT COUNT(*) FROM {fact} f "
            f"LEFT JOIN {dim} d ON f.{fk} = d.{dim_key} "
            f"WHERE f.{fk} IS NOT NULL AND d.{dim_key} IS NULL"
        ),
    )


def null_values(table: str, column: str) -> Check:
    """Count rows where ``column`` is NULL."""
    return Check(
        name=f"{table}.{column} is never null",
        category="completeness",
        sql=f"SELECT COUNT(*) FROM {table} WHERE {column} IS NULL",
    )


def duplicate_keys(table: str, columns: Iterable[str]) -> Check:
    """Count key values that appear more than once (the declared grain)."""
    cols = ", ".join(columns)
    return Check(
        name=f"{table} is unique on ({cols})",
        category="uniqueness",
        sql=(
            f"SELECT COUNT(*) FROM (SELECT {cols} FROM {table} "
            f"GROUP BY {cols} HAVING COUNT(*) > 1) dup"
        ),
    )


def rule(name: str, table: str, violation_predicate: str) -> Check:
    """Count rows in ``table`` matching a business-rule violation predicate."""
    return Check(
        name=name,
        category="business_rule",
        sql=f"SELECT COUNT(*) FROM {table} WHERE {violation_predicate}",
    )


# ---------------------------------------------------------------------------
# The warehouse contract (mirrors Database/schema_creation.sql)
# ---------------------------------------------------------------------------

DIMENSIONS = {
    "dim_date": "date_key",
    "dim_geography": "geography_key",
    "dim_customer": "customer_key",
    "dim_product": "product_key",
    "dim_seller": "seller_key",
    "dim_payment_type": "payment_type_key",
    "dim_order_status": "order_status_key",
}

FOREIGN_KEYS = [
    ("fact_sales", "customer_key", "dim_customer", "customer_key"),
    ("fact_sales", "product_key", "dim_product", "product_key"),
    ("fact_sales", "seller_key", "dim_seller", "seller_key"),
    ("fact_sales", "purchase_date_key", "dim_date", "date_key"),
    ("fact_sales", "payment_type_key", "dim_payment_type", "payment_type_key"),
    ("fact_delivery_performance", "customer_key", "dim_customer", "customer_key"),
    ("fact_delivery_performance", "seller_key", "dim_seller", "seller_key"),
    ("fact_delivery_performance", "order_date_key", "dim_date", "date_key"),
    ("fact_delivery_performance", "delivered_date_key", "dim_date", "date_key"),
    ("fact_delivery_performance", "order_status_key", "dim_order_status", "order_status_key"),
    ("fact_customer_reviews", "customer_key", "dim_customer", "customer_key"),
    ("fact_customer_reviews", "product_key", "dim_product", "product_key"),
    ("fact_customer_reviews", "seller_key", "dim_seller", "seller_key"),
    ("fact_customer_reviews", "review_date_key", "dim_date", "date_key"),
]

GRAINS = [
    ("fact_sales", ["order_id", "order_item_id"]),
    ("fact_delivery_performance", ["order_id"]),
    ("fact_customer_reviews", ["review_id"]),
    ("dim_product", ["product_id"]),
    ("dim_seller", ["seller_id"]),
    ("dim_date", ["full_date"]),
]

REQUIRED_COLUMNS = [
    ("fact_sales", "item_price"),
    ("fact_sales", "total_item_value"),
    ("fact_delivery_performance", "order_value"),
    ("fact_customer_reviews", "review_score"),
    ("dim_customer", "customer_unique_id"),
    ("dim_product", "product_category_english"),
]

BUSINESS_RULES = [
    rule(
        "fact_sales.total_item_value = item_price + freight_value",
        "fact_sales",
        "ABS(total_item_value - (item_price + freight_value)) > 0.01",
    ),
    rule(
        "fact_sales measures are non-negative",
        "fact_sales",
        "item_price < 0 OR freight_value < 0 OR payment_value < 0",
    ),
    rule(
        "review_score is between 1 and 5",
        "fact_customer_reviews",
        "review_score < 1 OR review_score > 5",
    ),
    rule(
        "delivered orders have a delivery date",
        "fact_delivery_performance",
        "is_delivered = TRUE AND delivered_date_key IS NULL",
    ),
    Check(
        name="dim_customer has one current SCD2 version per customer_id",
        category="business_rule",
        sql=(
            "SELECT COUNT(*) FROM (SELECT customer_id FROM dim_customer "
            "WHERE is_current = TRUE GROUP BY customer_id HAVING COUNT(*) > 1) scd"
        ),
    ),
]


def warehouse_checks() -> list[Check]:
    """All checks for the Olist warehouse."""
    checks: list[Check] = []
    for table in [*DIMENSIONS, "fact_sales", "fact_delivery_performance", "fact_customer_reviews"]:
        checks.append(min_row_count(table))
    checks += [orphaned_foreign_keys(*fk) for fk in FOREIGN_KEYS]
    checks += [duplicate_keys(table, cols) for table, cols in GRAINS]
    checks += [null_values(table, col) for table, col in REQUIRED_COLUMNS]
    checks += BUSINESS_RULES
    return checks


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def run_checks(conn: Connection, checks: Iterable[Check]) -> list[CheckResult]:
    """Execute ``checks`` and return one result per check."""
    results = []
    for check in checks:
        violations = int(conn.execute(text(check.sql)).scalar_one())
        results.append(
            CheckResult(check.name, check.category, violations, violations <= check.threshold)
        )
    return results


def format_report(results: list[CheckResult]) -> str:
    """Human-readable report, failures first."""
    passed = sum(r.passed for r in results)
    lines = [f"Data quality: {passed}/{len(results)} checks passed"]
    for r in sorted(results, key=lambda r: (r.passed, r.category, r.name)):
        status = "PASS" if r.passed else "FAIL"
        lines.append(f"  [{status}] {r.category:<22} {r.name} (violations: {r.violations})")
    return "\n".join(lines)
