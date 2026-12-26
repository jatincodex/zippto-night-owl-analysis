-- M1 checks against staged tables:
-- orders_raw, orders_cleaned, refunds_cleaned, stores, customers, and riders.
-- Load the CSV files without editing them before running these checks.

-- Q10 duplicate delivered rows removed by order_id after test rows are excluded.
-- The pipeline removes a duplicate ID only when normalized transaction facts agree.
WITH eligible AS (
    SELECT
        order_id, customer_id, store_id, rider_id,
        CASE LOWER(TRIM(city))
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr' THEN 'Bengaluru'
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bombay' THEN 'Mumbai'
            WHEN 'mumbai' THEN 'Mumbai'
            WHEN 'gurgaon' THEN 'Gurugram'
            WHEN 'gurugram' THEN 'Gurugram'
            WHEN 'hyd' THEN 'Hyderabad'
            WHEN 'hyderabad' THEN 'Hyderabad'
            ELSE TRIM(city)
        END AS city,
        CASE WHEN source_system = 'legacy_pos'
            THEN datetime(created_at, '+5 hours', '+30 minutes')
            ELSE datetime(created_at)
        END AS created_at_ist,
        status, gmv, discount, delivery_fee, promo_code, promised_minutes,
        delivered_minutes, is_test
    FROM orders_raw
    WHERE UPPER(TRIM(is_test)) = 'FALSE'
      AND status = 'DELIVERED'
), payloads AS (
    SELECT order_id, customer_id, store_id, rider_id, city, created_at_ist,
           status, gmv, discount, delivery_fee, promo_code, promised_minutes,
           delivered_minutes, is_test, COUNT(*) AS rows_in_payload
    FROM eligible
    GROUP BY order_id, customer_id, store_id, rider_id, city, created_at_ist,
             status, gmv, discount, delivery_fee, promo_code, promised_minutes,
             delivered_minutes, is_test
), order_id_audit AS (
    SELECT order_id, SUM(rows_in_payload) AS total_rows,
           COUNT(*) AS distinct_normalized_payloads
    FROM payloads
    GROUP BY order_id
)
SELECT
    COALESCE(SUM(CASE WHEN distinct_normalized_payloads = 1 THEN total_rows - 1 ELSE 0 END), 0)
        AS duplicate_delivered_rows,
    SUM(CASE WHEN distinct_normalized_payloads > 1 THEN 1 ELSE 0 END)
        AS conflicting_order_id_groups
FROM order_id_audit;

-- Exact full-row duplicate excess is a different audit from repeated order IDs.
SELECT COALESCE(SUM(duplicate_count - 1), 0) AS exact_full_row_duplicate_excess
FROM (
    SELECT customer_id, store_id, rider_id, city, created_at, source_system,
           status, gmv, discount, delivery_fee, promo_code, promised_minutes,
           delivered_minutes, is_test, order_id, COUNT(*) AS duplicate_count
    FROM orders_raw
    GROUP BY customer_id, store_id, rider_id, city, created_at, source_system,
             status, gmv, discount, delivery_fee, promo_code, promised_minutes,
             delivered_minutes, is_test, order_id
    HAVING COUNT(*) > 1
);

-- Raw duplicate order IDs are not necessarily duplicate full rows.
SELECT order_id, COUNT(*) AS row_count, COUNT(DISTINCT status) AS status_count
FROM orders_raw
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY row_count DESC, order_id;

-- Check refund/delivered ID overlap on raw rows before any deduplication.
SELECT COUNT(DISTINCT refunded.order_id) AS refund_delivered_shared_order_ids
FROM orders_raw AS refunded
JOIN orders_raw AS delivered
  ON delivered.order_id = refunded.order_id
WHERE refunded.status = 'REFUNDED'
  AND delivered.status = 'DELIVERED';

-- Q11 uses explicit UTC timestamp markers; compare with the legacy source label.
SELECT
    SUM(CASE WHEN created_at LIKE '%Z' OR created_at LIKE '%+00:00' THEN 1 ELSE 0 END)
        AS explicit_utc_rows,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END)
        AS legacy_pos_rows,
    SUM(CASE
        WHEN (created_at LIKE '%Z' OR created_at LIKE '%+00:00')
             != (source_system = 'legacy_pos')
        THEN 1 ELSE 0
    END) AS source_timestamp_mismatch_rows
FROM orders_raw;

-- Foreign-key checks on the delivered order base.
SELECT
    SUM(CASE WHEN c.customer_id IS NULL THEN 1 ELSE 0 END) AS missing_customer_rows,
    SUM(CASE WHEN s.store_id IS NULL THEN 1 ELSE 0 END) AS missing_store_rows,
    SUM(CASE WHEN r.rider_id IS NULL THEN 1 ELSE 0 END) AS missing_rider_rows
FROM orders_cleaned AS o
LEFT JOIN customers AS c ON c.customer_id = o.customer_id
LEFT JOIN stores AS s ON s.store_id = o.store_id
LEFT JOIN riders AS r ON r.rider_id = o.rider_id;

-- City should agree with the referenced store after canonicalization.
SELECT COUNT(*) AS order_store_city_mismatch_rows
FROM orders_cleaned AS o
JOIN stores AS s ON s.store_id = o.store_id
WHERE o.city <> s.city;

-- Week coverage is based on the local calendar date in created_at_ist.
SELECT COUNT(*) AS delivered_week_count, SUM(order_count) AS delivered_row_count
FROM (
    SELECT
        date(
            substr(created_at_ist, 1, 10),
            '-' || ((CAST(strftime('%w', substr(created_at_ist, 1, 10)) AS INTEGER) + 6) % 7)
                || ' days'
        ) AS week_start_ist,
        COUNT(*) AS order_count
    FROM orders_cleaned
    GROUP BY week_start_ist
);

-- Refund rows stay separate and remain traceable using order_id.
SELECT
    COUNT(*) AS refund_rows,
    SUM(CASE WHEN o.order_id IS NOT NULL THEN 1 ELSE 0 END) AS linked_to_delivered_order_id
FROM refunds_cleaned AS f
LEFT JOIN orders_cleaned AS o ON o.order_id = f.order_id;
