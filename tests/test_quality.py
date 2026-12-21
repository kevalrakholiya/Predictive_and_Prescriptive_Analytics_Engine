"""Unit tests for the data-quality checks, run on an in-memory SQLite star schema."""

import pytest
from sqlalchemy import create_engine, text

from analytics_engine.quality import (
    duplicate_keys,
    format_report,
    min_row_count,
    null_values,
    orphaned_foreign_keys,
    run_checks,
    warehouse_checks,
)

DDL = """
CREATE TABLE dim_date (date_key INTEGER PRIMARY KEY, full_date TEXT);
CREATE TABLE dim_geography (geography_key INTEGER PRIMARY KEY);
CREATE TABLE dim_customer (customer_key INTEGER PRIMARY KEY, customer_id TEXT,
    customer_unique_id TEXT, is_current BOOLEAN);
CREATE TABLE dim_product (product_key INTEGER PRIMARY KEY, product_id TEXT,
    product_category_english TEXT);
CREATE TABLE dim_seller (seller_key INTEGER PRIMARY KEY, seller_id TEXT);
CREATE TABLE dim_payment_type (payment_type_key INTEGER PRIMARY KEY);
CREATE TABLE dim_order_status (order_status_key INTEGER PRIMARY KEY);
CREATE TABLE fact_sales (order_id TEXT, order_item_id INTEGER, customer_key INTEGER,
    product_key INTEGER, seller_key INTEGER, purchase_date_key INTEGER, payment_type_key INTEGER,
    item_price REAL, freight_value REAL, total_item_value REAL, payment_value REAL);
CREATE TABLE fact_delivery_performance (order_id TEXT, customer_key INTEGER, seller_key INTEGER,
    order_date_key INTEGER, delivered_date_key INTEGER, order_status_key INTEGER,
    order_value REAL, is_delivered BOOLEAN);
CREATE TABLE fact_customer_reviews (review_id TEXT, customer_key INTEGER, product_key INTEGER,
    seller_key INTEGER, review_date_key INTEGER, review_score INTEGER);
"""

SEED = """
INSERT INTO dim_date VALUES (1, '2018-01-01'), (2, '2018-01-05');
INSERT INTO dim_geography VALUES (1);
INSERT INTO dim_customer VALUES (1, 'c1', 'u1', TRUE), (2, 'c2', 'u2', TRUE);
INSERT INTO dim_product VALUES (1, 'p1', 'housewares');
INSERT INTO dim_seller VALUES (1, 's1');
INSERT INTO dim_payment_type VALUES (1);
INSERT INTO dim_order_status VALUES (1);
INSERT INTO fact_sales VALUES
    ('o1', 1, 1, 1, 1, 1, 1, 100.0, 10.0, 110.0, 110.0),
    ('o2', 1, 2, 1, 1, 1, 1, 50.0, 5.0, 55.0, 55.0);
INSERT INTO fact_delivery_performance VALUES
    ('o1', 1, 1, 1, 2, 1, 110.0, TRUE),
    ('o2', 2, 1, 1, NULL, 1, 55.0, FALSE);
INSERT INTO fact_customer_reviews VALUES ('r1', 1, 1, 1, 2, 5);
"""


@pytest.fixture
def conn():
    engine = create_engine("sqlite://")
    with engine.connect() as connection:
        for stmt in (DDL + SEED).split(";"):
            if stmt.strip():
                connection.execute(text(stmt))
        yield connection


def failures(conn):
    return {r.name: r.violations for r in run_checks(conn, warehouse_checks()) if not r.passed}


def test_clean_warehouse_passes_every_check(conn):
    results = run_checks(conn, warehouse_checks())
    assert len(results) > 30
    assert all(r.passed for r in results), format_report(results)


def test_orphaned_foreign_key_is_detected(conn):
    conn.execute(text("INSERT INTO fact_sales VALUES ('o3',1,99,1,1,1,1,10,1,11,11)"))
    assert failures(conn) == {"fact_sales.customer_key -> dim_customer.customer_key": 1}


def test_duplicate_grain_is_detected(conn):
    conn.execute(text("INSERT INTO fact_sales VALUES ('o1',1,1,1,1,1,1,100,10,110,110)"))
    assert failures(conn) == {"fact_sales is unique on (order_id, order_item_id)": 1}


def test_business_rules_are_detected(conn):
    conn.execute(text("UPDATE fact_sales SET total_item_value = 999 WHERE order_id = 'o1'"))
    conn.execute(text("UPDATE fact_customer_reviews SET review_score = 7"))
    conn.execute(text("UPDATE fact_delivery_performance SET is_delivered = TRUE"))
    assert failures(conn) == {
        "fact_sales.total_item_value = item_price + freight_value": 1,
        "review_score is between 1 and 5": 1,
        "delivered orders have a delivery date": 1,
    }


def test_scd2_current_version_is_unique(conn):
    conn.execute(text("INSERT INTO dim_customer VALUES (3, 'c1', 'u1', TRUE)"))
    assert failures(conn) == {"dim_customer has one current SCD2 version per customer_id": 1}


def test_individual_builders(conn):
    conn.execute(text("UPDATE dim_product SET product_category_english = NULL"))
    checks = [
        min_row_count("fact_sales", 3),
        null_values("dim_product", "product_category_english"),
        duplicate_keys("dim_customer", ["customer_unique_id"]),
        orphaned_foreign_keys("fact_sales", "seller_key", "dim_seller", "seller_key"),
    ]
    passed = [r.passed for r in run_checks(conn, checks)]
    assert passed == [False, False, True, True]


def test_report_lists_failures_first(conn):
    conn.execute(text("DELETE FROM dim_geography"))
    report = format_report(run_checks(conn, warehouse_checks()))
    lines = report.splitlines()
    assert "checks passed" in lines[0]
    assert lines[1].lstrip().startswith("[FAIL]") and "dim_geography" in lines[1]
