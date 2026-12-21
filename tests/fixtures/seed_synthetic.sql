-- =====================================================
-- Synthetic seed data for the Olist star schema
-- =====================================================
-- A small, deterministic data set that respects every key, CHECK and
-- UNIQUE constraint in Database/schema_creation.sql. It exists so the
-- schema, the analytical queries and the Python data-quality checks can be
-- exercised end to end (locally and in CI) without the Kaggle download.
--
-- Usage:  psql -v ON_ERROR_STOP=1 -d <db> -f tests/fixtures/seed_synthetic.sql
-- =====================================================

SELECT setseed(0.42);

-- ---------- dim_date: one row per calendar day, in date order ----------
INSERT INTO dim_date (full_date, day_of_week, day_name, day_of_month,
                      month_number, month_name, quarter_number, year_number, is_weekend)
SELECT d::date,
       EXTRACT(DOW FROM d)::int + 1,
       TRIM(TO_CHAR(d, 'Day')),
       EXTRACT(DAY FROM d)::int,
       EXTRACT(MONTH FROM d)::int,
       TRIM(TO_CHAR(d, 'Month')),
       EXTRACT(QUARTER FROM d)::int,
       EXTRACT(YEAR FROM d)::int,
       EXTRACT(DOW FROM d) IN (0, 6)
FROM generate_series('2016-09-01'::date, '2018-12-31'::date, interval '1 day') AS d
ORDER BY d;

-- ---------- small lookup dimensions ----------
INSERT INTO dim_payment_type (payment_type, payment_method_category) VALUES
    ('credit_card', 'Card'), ('debit_card', 'Card'), ('boleto', 'Cash'), ('voucher', 'Digital');

INSERT INTO dim_order_status (order_status, status_category, is_final_status) VALUES
    ('delivered', 'Completed', TRUE), ('shipped', 'In Progress', FALSE),
    ('processing', 'In Progress', FALSE), ('canceled', 'Cancelled', TRUE);

-- ---------- geography, customers, sellers, products ----------
CREATE TEMP TABLE states (state text, region text, n int);
INSERT INTO states VALUES
    ('SP', 'Southeast', 0), ('RJ', 'Southeast', 1), ('MG', 'Southeast', 2),
    ('RS', 'South', 3), ('PR', 'South', 4), ('BA', 'Northeast', 5),
    ('PE', 'Northeast', 6), ('GO', 'Center-West', 7), ('AM', 'North', 8);

INSERT INTO dim_geography (zip_code, city, state, region, latitude, longitude)
SELECT LPAD((10000 + g)::text, 5, '0'), 'city_' || g, s.state, s.region,
       ROUND((-30 + random() * 25)::numeric, 7), ROUND((-60 + random() * 25)::numeric, 7)
FROM generate_series(0, 89) AS g
JOIN states s ON s.n = g % 9;

INSERT INTO dim_customer (customer_id, customer_unique_id, customer_zip_code, customer_city,
                          customer_state, customer_region, effective_date)
SELECT 'cust_' || c, 'cu_' || (c % 220), g.zip_code, g.city, g.state, g.region, '2016-09-01'
FROM generate_series(1, 300) AS c
JOIN dim_geography g ON g.geography_key = 1 + (c % 90);

INSERT INTO dim_seller (seller_id, seller_zip_code, seller_city, seller_state, seller_region)
SELECT 'seller_' || s, g.zip_code, g.city, g.state, g.region
FROM generate_series(1, 25) AS s
JOIN dim_geography g ON g.geography_key = 1 + ((s * 7) % 90);

INSERT INTO dim_product (product_id, product_category_portuguese, product_category_english,
                         product_name_length, product_photos_qty, product_weight_grams,
                         product_length_cm, product_height_cm, product_width_cm,
                         product_volume_cm3, product_size_category, product_category_level_1,
                         has_complete_attributes)
SELECT 'prod_' || p, cat.pt, cat.en, 20 + p % 40, 1 + p % 5, w, l, h, wd, l * h * wd,
       CASE WHEN l * h * wd < 2000 THEN 'Small' WHEN l * h * wd < 10000 THEN 'Medium'
            WHEN l * h * wd < 40000 THEN 'Large' ELSE 'XLarge' END,
       cat.lvl1, TRUE
FROM generate_series(1, 60) AS p
CROSS JOIN LATERAL (SELECT 100 + (p * 137) % 9000 AS w, 10 + p % 50 AS l,
                           5 + (p * 3) % 40 AS h, 8 + (p * 5) % 45 AS wd) dims
JOIN (VALUES (0, 'cama_mesa_banho', 'bed_bath_table', 'Home'),
             (1, 'beleza_saude', 'health_beauty', 'Personal Care'),
             (2, 'esporte_lazer', 'sports_leisure', 'Leisure'),
             (3, 'informatica_acessorios', 'computers_accessories', 'Electronics'),
             (4, 'moveis_decoracao', 'furniture_decor', 'Home'),
             (5, 'utilidades_domesticas', 'housewares', 'Home')) AS cat(n, pt, en, lvl1)
  ON cat.n = p % 6;

-- ---------- orders: one row per order, used to build all three facts ----------
CREATE TEMP TABLE orders AS
SELECT o AS n,
       'order_' || o AS order_id,
       1 + (o * 13) % 300 AS customer_key,
       1 + (o * 7 + o / 37) % 25 AS seller_key,
       1 + (o % 4) AS payment_type_key,
       1 + (o % 2) AS item_count,
       (1 + floor(random() * 700))::int AS order_date_key,
       (5 + floor(random() * 25))::int AS est_days,
       (2 + floor(random() * 35))::int AS actual_days
FROM generate_series(1, 600) AS o;

-- fact_sales: one row per order item
INSERT INTO fact_sales (order_id, order_item_id, customer_key, product_key, seller_key,
                        purchase_date_key, payment_type_key, item_price, freight_value,
                        total_item_value, payment_value, quantity)
SELECT o.order_id, i, o.customer_key, 1 + ((o.n + i * 11) % 60), o.seller_key,
       o.order_date_key, o.payment_type_key, price, freight, price + freight, price + freight, 1
FROM orders o
CROSS JOIN LATERAL generate_series(1, o.item_count) AS i
CROSS JOIN LATERAL (SELECT ROUND((20 + random() * 380)::numeric, 2) AS price,
                           ROUND((5 + random() * 45)::numeric, 2) AS freight) v;

-- fact_delivery_performance: one row per order (5% still in transit)
INSERT INTO fact_delivery_performance (order_id, customer_key, seller_key, order_date_key,
        approved_date_key, delivered_date_key, est_delivery_date_key, order_status_key,
        order_value, freight_value, item_count, estimated_delivery_days, actual_delivery_days,
        delivery_delay_days, delivery_performance_score, is_on_time, is_delivered)
SELECT o.order_id, o.customer_key, o.seller_key, o.order_date_key, o.order_date_key,
       CASE WHEN delivered THEN o.order_date_key + o.actual_days END,
       o.order_date_key + o.est_days,
       CASE WHEN delivered THEN 1 ELSE 2 END,
       s.order_value, s.freight_value, o.item_count, o.est_days,
       CASE WHEN delivered THEN o.actual_days END,
       CASE WHEN delivered THEN o.actual_days - o.est_days END,
       CASE WHEN delivered THEN ROUND(GREATEST(0, LEAST(1,
            1 - (o.actual_days - o.est_days)::numeric / 30)), 2) END,
       CASE WHEN delivered THEN o.actual_days <= o.est_days END,
       delivered
FROM orders o
CROSS JOIN LATERAL (SELECT o.n % 20 <> 0 AS delivered) d
JOIN (SELECT order_id, SUM(total_item_value) AS order_value, SUM(freight_value) AS freight_value
      FROM fact_sales GROUP BY order_id) s ON s.order_id = o.order_id;

-- fact_customer_reviews: one review per delivered order, about its first item.
-- Late deliveries skew toward low scores so the model has signal to learn.
INSERT INTO fact_customer_reviews (review_id, order_id, customer_key, product_key, seller_key,
        review_date_key, review_score, review_score_category, is_positive_review,
        is_negative_review, has_comment)
SELECT 'review_' || f.order_id, f.order_id, f.customer_key, fs.product_key, f.seller_key,
       f.delivered_date_key, score,
       CASE score WHEN 5 THEN 'Excellent' WHEN 4 THEN 'Good' WHEN 3 THEN 'Fair' ELSE 'Poor' END,
       score >= 4, score <= 2, random() < 0.4
FROM fact_delivery_performance f
JOIN fact_sales fs ON fs.order_id = f.order_id AND fs.order_item_id = 1
CROSS JOIN LATERAL (SELECT GREATEST(1, LEAST(5,
        CASE WHEN f.is_on_time THEN 4 + floor(random() * 2) ELSE 1 + floor(random() * 4) END
    ))::int AS score) s
WHERE f.is_delivered;

DROP TABLE orders;
DROP TABLE states;

ANALYZE;
