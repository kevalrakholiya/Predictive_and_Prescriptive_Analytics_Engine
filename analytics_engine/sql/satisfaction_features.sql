-- Review-level feature set for the customer satisfaction model.
-- One row per delivered, reviewed order item, joined across the three facts
-- and the customer, seller and product dimensions.
-- Same query as the feature-extraction step in Analytics/predictive_analysis.ipynb.
SELECT
    fcr.review_key,
    fcr.order_id,
    fcr.review_score,

    -- Customer demographics
    dc.customer_state,
    dc.customer_region,

    -- Seller information
    ds.seller_state,
    ds.seller_region,

    -- Product characteristics
    dp.product_category_english,
    dp.product_category_level_1,
    dp.product_weight_grams,
    dp.product_size_category,
    COALESCE(dp.product_length_cm * dp.product_height_cm * dp.product_width_cm, 0) as product_volume_cm3,

    -- Order financial metrics
    fs.total_item_value,
    fs.freight_value,
    fs.payment_value,

    -- Delivery performance (key satisfaction driver)
    fdp.estimated_delivery_days,
    fdp.actual_delivery_days,
    fdp.delivery_delay_days,
    fdp.is_on_time,
    fdp.order_value as total_order_value,
    fdp.item_count,

    -- Geographic distance factor
    CASE
        WHEN dc.customer_state = ds.seller_state THEN 'Same State'
        WHEN dc.customer_region = ds.seller_region THEN 'Same Region'
        ELSE 'Different Region'
    END as shipping_distance,

    -- Price competitiveness
    CASE
        WHEN fs.total_item_value > (fs.total_item_value + fs.freight_value) * 0.8 THEN 'Low Freight'
        WHEN fs.freight_value > fs.total_item_value * 0.3 THEN 'High Freight'
        ELSE 'Normal Freight'
    END as freight_category,

    -- Order complexity
    CASE
        WHEN fdp.item_count = 1 THEN 'Simple'
        WHEN fdp.item_count <= 3 THEN 'Medium'
        ELSE 'Complex'
    END as order_complexity

FROM fact_customer_reviews fcr
JOIN dim_customer dc ON fcr.customer_key = dc.customer_key
JOIN dim_seller ds ON fcr.seller_key = ds.seller_key
JOIN dim_product dp ON fcr.product_key = dp.product_key
JOIN fact_sales fs ON fcr.order_id = fs.order_id AND fcr.product_key = fs.product_key
JOIN fact_delivery_performance fdp ON fcr.order_id = fdp.order_id
WHERE fcr.review_score IS NOT NULL
    AND fdp.is_delivered = true
    AND dc.is_current = true
    AND dp.product_weight_grams > 0
    AND fdp.actual_delivery_days IS NOT NULL
ORDER BY fcr.review_key;
