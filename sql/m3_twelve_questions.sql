-- M3 exact 12-business-question queries.
-- Staging table names: orders_cleaned, refunds_cleaned, stores,
-- experiment_assignment, cost_rider_by_hour, cost_sheet.
-- created_at_ist is an ISO timestamp in Asia/Kolkata.

-- Q1:
SELECT COUNT(*) AS delivered_orders
FROM orders_cleaned;

-- Q2:
WITH since_launch_delivered AS (
    SELECT city, CAST(gmv AS REAL) AS gmv
    FROM orders_cleaned
    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'
      AND created_at_ist < '2026-11-23T00:00:00+05:30'
),
since_launch_refunds AS (
    SELECT city, CAST(gmv AS REAL) AS gmv
    FROM refunds_cleaned
    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'
      AND created_at_ist < '2026-11-23T00:00:00+05:30'
),
net_gmv AS (
    SELECT city, SUM(gmv) AS net_gmv
    FROM (
        SELECT city, gmv FROM since_launch_delivered
        UNION ALL
        SELECT city, gmv FROM since_launch_refunds
    )
    GROUP BY city
)
SELECT city, ROUND(net_gmv, 2) AS exact_net_gmv
FROM net_gmv
ORDER BY net_gmv DESC, city ASC;

-- Q3:
SELECT
    ROUND(
        100.0 * SUM(CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END)
        / COUNT(*),
        2
    ) AS night_share_pct
FROM orders_cleaned
WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'
  AND created_at_ist < '2026-11-23T00:00:00+05:30';

-- Q4:
SELECT
    CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,
    ROUND(AVG(CAST(gmv AS REAL)), 2) AS average_gmv
FROM orders_cleaned
WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'
  AND created_at_ist < '2026-11-23T00:00:00+05:30'
GROUP BY hour_band
ORDER BY hour_band;

-- Q5:
SELECT
    CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,
    ROUND(
        100.0 * SUM(CASE WHEN CAST(delivered_minutes AS REAL) <= CAST(promised_minutes AS REAL) THEN 1 ELSE 0 END)
        / COUNT(*),
        2
    ) AS on_time_pct
FROM orders_cleaned
WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'
  AND created_at_ist < '2026-11-23T00:00:00+05:30'
GROUP BY hour_band
ORDER BY hour_band;

-- Q6:
WITH params AS (
    SELECT 0.22 AS gross_margin, 7.0 AS packaging_cost, 2300.0 AS fixed_per_store_night
),
since_launch AS (
    SELECT o.*,
           0.22 * (CAST(o.gmv AS REAL) - CAST(o.discount AS REAL)) + CAST(o.delivery_fee AS REAL) AS net_revenue,
           CAST(c.rider_cost_per_order AS REAL) AS rider_cost,
           CASE WHEN CAST(o.order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END AS is_night
    FROM orders_cleaned o
    JOIN cost_rider_by_hour c
      ON c.hour = CAST(o.order_hour_ist AS INTEGER)
    CROSS JOIN params
    WHERE o.created_at_ist >= '2026-09-28T00:00:00+05:30'
      AND o.created_at_ist < '2026-11-23T00:00:00+05:30'
),
fixed_cost AS (
    SELECT
        16 * 56 * 2300.0 AS total_fixed_cost,
        SUM(is_night) AS night_order_count
    FROM since_launch
),
with_cm AS (
    SELECT s.*,
           CASE WHEN s.is_night = 1 THEN f.total_fixed_cost / f.night_order_count ELSE 0.0 END AS fixed_cost,
           s.net_revenue - s.rider_cost - 7.0 -
           CASE WHEN s.is_night = 1 THEN f.total_fixed_cost / f.night_order_count ELSE 0.0 END AS contribution_margin
    FROM since_launch s
    CROSS JOIN fixed_cost f
)
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS hour_band,
    ROUND(AVG(contribution_margin), 2) AS contribution_margin_per_order
FROM with_cm
GROUP BY hour_band
ORDER BY hour_band;

-- Q7:
WITH params AS (
    SELECT 16 * 56 * 2300.0 AS total_fixed_cost
),
since_launch_night AS (
    SELECT o.*,
           0.22 * (CAST(o.gmv AS REAL) - CAST(o.discount AS REAL)) + CAST(o.delivery_fee AS REAL)
           - CAST(c.rider_cost_per_order AS REAL) - 7.0 AS variable_margin
    FROM orders_cleaned o
    JOIN cost_rider_by_hour c
      ON c.hour = CAST(o.order_hour_ist AS INTEGER)
    WHERE o.created_at_ist >= '2026-09-28T00:00:00+05:30'
      AND o.created_at_ist < '2026-11-23T00:00:00+05:30'
      AND CAST(o.order_hour_ist AS INTEGER) BETWEEN 0 AND 3
),
fixed_cost AS (
    SELECT total_fixed_cost,
           (SELECT COUNT(*) FROM since_launch_night) AS night_order_count
    FROM params
),
city_cm AS (
    SELECT n.city,
           SUM(n.variable_margin - f.total_fixed_cost / f.night_order_count) AS contribution_margin,
           COUNT(*) AS night_order_count
    FROM since_launch_night n
    CROSS JOIN fixed_cost f
    GROUP BY n.city
)
SELECT city, ROUND(contribution_margin / night_order_count, 2) AS contribution_margin_per_night_order
FROM city_cm
ORDER BY contribution_margin_per_night_order ASC, city ASC
LIMIT 1;

-- Q8:
WITH night_customers AS (
    SELECT customer_id, COUNT(*) AS night_order_count
    FROM orders_cleaned
    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'
      AND created_at_ist < '2026-11-23T00:00:00+05:30'
      AND CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3
    GROUP BY customer_id
)
SELECT ROUND(
    100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*),
    2
) AS night_repeat_rate_pct
FROM night_customers;

-- Q9:
WITH delivered_gmv AS (
    SELECT
        CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,
        SUM(CAST(gmv AS REAL)) AS gmv
    FROM orders_cleaned
    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'
      AND created_at_ist < '2026-11-23T00:00:00+05:30'
    GROUP BY hour_band
),
refunded_gmv AS (
    SELECT
        CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,
        ABS(SUM(CAST(gmv AS REAL))) AS refunded_gmv
    FROM refunds_cleaned
    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'
      AND created_at_ist < '2026-11-23T00:00:00+05:30'
    GROUP BY hour_band
)
SELECT d.hour_band,
       ROUND(100.0 * r.refunded_gmv / d.gmv, 2) AS refund_rate_pct
FROM delivered_gmv d
JOIN refunded_gmv r ON r.hour_band = d.hour_band
ORDER BY d.hour_band;

-- Q10:
SELECT COUNT(*) AS duplicate_delivered_rows_removed
FROM (
    SELECT order_id
    FROM orders_raw
    WHERE UPPER(TRIM(is_test)) = 'FALSE'
      AND status = 'DELIVERED'
    GROUP BY order_id
    HAVING COUNT(*) > 1
);

-- Q11:
SELECT COUNT(*) AS raw_utc_rows
FROM orders_raw
WHERE created_at LIKE '%Z'
   OR created_at LIKE '%+00:00';

-- Q12:
WITH night_orders AS (
    SELECT order_id, customer_id
    FROM orders_cleaned
    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'
      AND created_at_ist < '2026-11-23T00:00:00+05:30'
      AND CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3
),
group_counts AS (
    SELECT
        experiment_group,
        COUNT(DISTINCT e.customer_id) AS assigned_users,
        COUNT(n.order_id) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN night_orders n ON n.customer_id = e.customer_id
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(CAST(night_orders AS REAL) / assigned_users, 6) AS night_orders_per_assigned_user
FROM group_counts;
