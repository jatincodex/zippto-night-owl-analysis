# CFO Memo — Night Delivery Pilot

**Decision:** Approve a constrained continuation of the night-delivery pilot, not a citywide scale-up, until the fixed-cost and variable-contribution gap is closed and the frequency lift survives post-novelty measurement.

## 3 Evidence Points

1. **Night economics are negative after fixed cost.** Since-launch night contribution margin is **INR -21.52 per delivered night order**. The allocation includes **INR 2,060,800.00** across **16 night-enabled stores** and **56 nights** (2026-09-28 through 2026-11-22) for **29,343** qualifying night orders. Gurugram is the weakest city at **INR -22.55 per night order**.

2. **Frequency increased, but conversion is not statistically conclusive.** Free delivery produced **0.746706 night orders per assigned user** versus **0.650129** for control, a **14.85% lift** (95% CI **0.066960–0.126193**, p < 0.00000001). Conversion was **21.5281%** versus **21.1750%**, a **0.3531 percentage-point lift** with 95% CI **-0.4307 to 1.1369 percentage points** (p = 0.37727946).

3. **Variable contribution fell and novelty faded.** Variable CM per assigned user was **INR 27.821053** for free delivery versus **INR 40.298440** for control, a difference of **INR -12.477387** (95% CI **INR -14.155448 to INR -10.799325**, p < 0.00000001). Free-delivery night orders per assigned user moved from **0.108399 in week 1** to **0.084226 in week 8**, while control moved from **0.079370 to 0.084250**.

## Key Risks & Mitigations

- **Fixed-cost drag:** negotiate off-peak rider/store capacity or retain only night-enabled stores with sufficient volume.
- **Novelty decay and margin drag:** run a 4-week holdback readout using incremental margin, not frequency alone.
- **Refund and attribution:** M1 found **0** REFUNDED/DELIVERED shared `order_id` values; retain refunds as a separate sensitivity in Q2/Q6/Q7/Q9.
- **Forecast uncertainty:** model outputs are directional, with residual 95% prediction intervals and no campaign-shock assumptions.

**Prepared:** 2026-12-26 IST. All figures reconcile to verified M1-M4 outputs.


<div class="pagebreak"></div>


**Submission note:** This report was generated at 2026-12-27T18:52+05:30. It falls at or after 2026-12-26 23:59 IST and should be treated as a post-cutoff submission revision.

# Consolidated Public Report

**Report generated:** 2026-12-27T18:52+05:30

## M1 — Data Quality & Audit

| Check                                |   Exact value | Basis                    |
|:-------------------------------------|--------------:|:-------------------------|
| Raw orders                           |        340249 | Verified input row count |
| Exact full-row duplicate excess      |          1133 | Raw audit                |
| Duplicate order-ID excess            |          3702 | Raw audit                |
| Q10 duplicate delivered rows removed |          3461 | Cleaned delivered base   |
| Q11 raw UTC-stamped rows             |        102224 | Raw UTC syntax           |
| Test orders excluded                 |           917 | is_test=True             |
| Refund rows retained separately      |         10128 | Negative status rows     |
| Cleaned delivered orders             |        316981 | 16 weeks                 |

### Refund and join checks

- REFUNDED/DELIVERED shared raw `order_id` count: **0**.
- City/store city mismatches: **0**.
- Cleaned customer/store/rider foreign-key misses: **0 / 0 / 0**.
- Canonical cities: Bengaluru, Mumbai, Gurugram, Hyderabad.

## M2 — Unit Economics Waterfall

| hour_band   | city      |   order_count |         gmv |      net_revenue |       rider_cost |   packaging_cost |   fixed_night_store_cost |   contribution_margin |   contribution_margin_per_order |
|:------------|:----------|--------------:|------------:|-----------------:|-----------------:|-----------------:|-------------------------:|----------------------:|--------------------------------:|
| Night       | Bengaluru |         10070 | 4.80663e+06 |      1.15194e+06 | 584060           |            70490 |                   707230 |     -209847           |                          -20.84 |
| Night       | Mumbai    |          8973 | 4.24368e+06 |      1.01402e+06 | 520434           |            62811 |                   630187 |     -199409           |                          -22.22 |
| Night       | Gurugram  |          5239 | 2.46962e+06 | 590356           | 303862           |            36673 |                   367942 |     -118122           |                          -22.55 |
| Night       | Hyderabad |          5061 | 2.42023e+06 | 580270           | 293538           |            35427 |                   355441 |     -104137           |                          -20.58 |
| Day         | Bengaluru |         97065 | 5.58736e+07 |      1.34966e+07 |      3.37884e+06 |           679455 |                        0 |           9.43829e+06 |                           97.24 |
| Day         | Mumbai    |         88057 | 5.0712e+07  |      1.22507e+07 |      3.06591e+06 |           616399 |                        0 |           8.56837e+06 |                           97.3  |
| Day         | Gurugram  |         51533 | 2.98012e+07 |      7.19496e+06 |      1.79421e+06 |           360731 |                        0 |           5.04001e+06 |                           97.8  |
| Day         | Hyderabad |         50983 | 2.93043e+07 |      7.07877e+06 |      1.77412e+06 |           356881 |                        0 |           4.94777e+06 |                           97.05 |

Fixed night-store cost: **INR 2,060,800.00** across 16 night-enabled stores and 56 nights. Night contribution margin: **INR -21.52 per order**; day contribution margin: **INR 97.17 per order**.

## M3 — 12 Business Questions

| Q# | Question | Exact Answer | Exact SQL Query |
|---|---|---|---|
| Q1 | How many delivered orders are there after cleaning (all 16 weeks)? | 316981 | `SELECT COUNT(*) AS delivered_orders<br>FROM orders_cleaned;` |
| Q2 | What is net GMV (GMV minus refunds) by city since launch? Rank the cities. | Bengaluru: 32115195.63; Mumbai: 29157537.18; Gurugram: 17012412.82; Hyderabad: 16809838.76 | `WITH since_launch_delivered AS (<br>    SELECT city, CAST(gmv AS REAL) AS gmv<br>    FROM orders_cleaned<br>    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'<br>      AND created_at_ist < '2026-11-23T00:00:00+05:30'<br>),<br>since_launch_refunds AS (<br>    SELECT city, CAST(gmv AS REAL) AS gmv<br>    FROM refunds_cleaned<br>    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'<br>      AND created_at_ist < '2026-11-23T00:00:00+05:30'<br>),<br>net_gmv AS (<br>    SELECT city, SUM(gmv) AS net_gmv<br>    FROM (<br>        SELECT city, gmv FROM since_launch_delivered<br>        UNION ALL<br>        SELECT city, gmv FROM since_launch_refunds<br>    )<br>    GROUP BY city<br>)<br>SELECT city, ROUND(net_gmv, 2) AS exact_net_gmv<br>FROM net_gmv<br>ORDER BY net_gmv DESC, city ASC;` |
| Q3 | What share of orders since launch are night orders (%)? | 16.89 | `SELECT<br>    ROUND(<br>        100.0 * SUM(CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END)<br>        / COUNT(*),<br>        2<br>    ) AS night_share_pct<br>FROM orders_cleaned<br>WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'<br>  AND created_at_ist < '2026-11-23T00:00:00+05:30';` |
| Q4 | What is the average GMV of night and day orders since launch? | Night: 475.08; Day: 575.30 | `SELECT<br>    CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,<br>    ROUND(AVG(CAST(gmv AS REAL)), 2) AS average_gmv<br>FROM orders_cleaned<br>WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'<br>  AND created_at_ist < '2026-11-23T00:00:00+05:30'<br>GROUP BY hour_band<br>ORDER BY hour_band;` |
| Q5 | What is the on-time % for night and day orders since launch? | Night: 80.31%; Day: 66.58% | `SELECT<br>    CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,<br>    ROUND(<br>        100.0 * SUM(CASE WHEN CAST(delivered_minutes AS REAL) <= CAST(promised_minutes AS REAL) THEN 1 ELSE 0 END)<br>        / COUNT(*),<br>        2<br>    ) AS on_time_pct<br>FROM orders_cleaned<br>WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'<br>  AND created_at_ist < '2026-11-23T00:00:00+05:30'<br>GROUP BY hour_band<br>ORDER BY hour_band;` |
| Q6 | What is contribution margin per order for night and day since launch? | Night: -21.52; Day: 97.17 | `WITH params AS (<br>    SELECT 0.22 AS gross_margin, 7.0 AS packaging_cost, 2300.0 AS fixed_per_store_night<br>),<br>since_launch AS (<br>    SELECT o.*,<br>           0.22 * (CAST(o.gmv AS REAL) - CAST(o.discount AS REAL)) + CAST(o.delivery_fee AS REAL) AS net_revenue,<br>           CAST(c.rider_cost_per_order AS REAL) AS rider_cost,<br>           CASE WHEN CAST(o.order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 1 ELSE 0 END AS is_night<br>    FROM orders_cleaned o<br>    JOIN cost_rider_by_hour c<br>      ON c.hour = CAST(o.order_hour_ist AS INTEGER)<br>    CROSS JOIN params<br>    WHERE o.created_at_ist >= '2026-09-28T00:00:00+05:30'<br>      AND o.created_at_ist < '2026-11-23T00:00:00+05:30'<br>),<br>fixed_cost AS (<br>    SELECT<br>        16 * 56 * 2300.0 AS total_fixed_cost,<br>        SUM(is_night) AS night_order_count<br>    FROM since_launch<br>),<br>with_cm AS (<br>    SELECT s.*,<br>           CASE WHEN s.is_night = 1 THEN f.total_fixed_cost / f.night_order_count ELSE 0.0 END AS fixed_cost,<br>           s.net_revenue - s.rider_cost - 7.0 -<br>           CASE WHEN s.is_night = 1 THEN f.total_fixed_cost / f.night_order_count ELSE 0.0 END AS contribution_margin<br>    FROM since_launch s<br>    CROSS JOIN fixed_cost f<br>)<br>SELECT<br>    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS hour_band,<br>    ROUND(AVG(contribution_margin), 2) AS contribution_margin_per_order<br>FROM with_cm<br>GROUP BY hour_band<br>ORDER BY hour_band;` |
| Q7 | Which city has the most negative contribution margin per night order? | Gurugram: -22.55 | `WITH params AS (<br>    SELECT 16 * 56 * 2300.0 AS total_fixed_cost<br>),<br>since_launch_night AS (<br>    SELECT o.*,<br>           0.22 * (CAST(o.gmv AS REAL) - CAST(o.discount AS REAL)) + CAST(o.delivery_fee AS REAL)<br>           - CAST(c.rider_cost_per_order AS REAL) - 7.0 AS variable_margin<br>    FROM orders_cleaned o<br>    JOIN cost_rider_by_hour c<br>      ON c.hour = CAST(o.order_hour_ist AS INTEGER)<br>    WHERE o.created_at_ist >= '2026-09-28T00:00:00+05:30'<br>      AND o.created_at_ist < '2026-11-23T00:00:00+05:30'<br>      AND CAST(o.order_hour_ist AS INTEGER) BETWEEN 0 AND 3<br>),<br>fixed_cost AS (<br>    SELECT total_fixed_cost,<br>           (SELECT COUNT(*) FROM since_launch_night) AS night_order_count<br>    FROM params<br>),<br>city_cm AS (<br>    SELECT n.city,<br>           SUM(n.variable_margin - f.total_fixed_cost / f.night_order_count) AS contribution_margin,<br>           COUNT(*) AS night_order_count<br>    FROM since_launch_night n<br>    CROSS JOIN fixed_cost f<br>    GROUP BY n.city<br>)<br>SELECT city, ROUND(contribution_margin / night_order_count, 2) AS contribution_margin_per_night_order<br>FROM city_cm<br>ORDER BY contribution_margin_per_night_order ASC, city ASC<br>LIMIT 1;` |
| Q8 | What is the night repeat rate? | 85.72% | `WITH night_customers AS (<br>    SELECT customer_id, COUNT(*) AS night_order_count<br>    FROM orders_cleaned<br>    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'<br>      AND created_at_ist < '2026-11-23T00:00:00+05:30'<br>      AND CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3<br>    GROUP BY customer_id<br>)<br>SELECT ROUND(<br>    100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*),<br>    2<br>) AS night_repeat_rate_pct<br>FROM night_customers;` |
| Q9 | What is the refund rate for night and day since launch? | Night: 3.68%; Day: 1.68% | `WITH delivered_gmv AS (<br>    SELECT<br>        CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,<br>        SUM(CAST(gmv AS REAL)) AS gmv<br>    FROM orders_cleaned<br>    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'<br>      AND created_at_ist < '2026-11-23T00:00:00+05:30'<br>    GROUP BY hour_band<br>),<br>refunded_gmv AS (<br>    SELECT<br>        CASE WHEN CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS hour_band,<br>        ABS(SUM(CAST(gmv AS REAL))) AS refunded_gmv<br>    FROM refunds_cleaned<br>    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'<br>      AND created_at_ist < '2026-11-23T00:00:00+05:30'<br>    GROUP BY hour_band<br>)<br>SELECT d.hour_band,<br>       ROUND(100.0 * r.refunded_gmv / d.gmv, 2) AS refund_rate_pct<br>FROM delivered_gmv d<br>JOIN refunded_gmv r ON r.hour_band = d.hour_band<br>ORDER BY d.hour_band;` |
| Q10 | How many duplicate order rows were removed? | 3461 | `SELECT COUNT(*) AS duplicate_delivered_rows_removed<br>FROM (<br>    SELECT order_id<br>    FROM orders_raw<br>    WHERE UPPER(TRIM(is_test)) = 'FALSE'<br>      AND status = 'DELIVERED'<br>    GROUP BY order_id<br>    HAVING COUNT(*) > 1<br>);` |
| Q11 | How many raw rows have timestamps stamped in UTC? | 102224 | `SELECT COUNT(*) AS raw_utc_rows<br>FROM orders_raw<br>WHERE created_at LIKE '%Z'<br>   OR created_at LIKE '%+00:00';` |
| Q12 | Night orders per assigned user for free-delivery and control, and lift? | Free delivery: 0.746706; Control: 0.650129; Lift: 14.85% | `WITH night_orders AS (<br>    SELECT order_id, customer_id<br>    FROM orders_cleaned<br>    WHERE created_at_ist >= '2026-09-28T00:00:00+05:30'<br>      AND created_at_ist < '2026-11-23T00:00:00+05:30'<br>      AND CAST(order_hour_ist AS INTEGER) BETWEEN 0 AND 3<br>),<br>group_counts AS (<br>    SELECT<br>        experiment_group,<br>        COUNT(DISTINCT e.customer_id) AS assigned_users,<br>        COUNT(n.order_id) AS night_orders<br>    FROM experiment_assignment e<br>    LEFT JOIN night_orders n ON n.customer_id = e.customer_id<br>    GROUP BY experiment_group<br>)<br>SELECT<br>    experiment_group,<br>    assigned_users,<br>    night_orders,<br>    ROUND(CAST(night_orders AS REAL) / assigned_users, 6) AS night_orders_per_assigned_user<br>FROM group_counts;` |


## M4 — Experiment Readout

| metric                              |    control |   free_delivery |   absolute_lift |   ci95_low |   ci95_high |   p_value | method                  |
|:------------------------------------|-----------:|----------------:|----------------:|-----------:|------------:|----------:|:------------------------|
| Night conversion (>=1 night order)  |   0.21175  |        0.215281 |        0.003531 |  -0.004307 |    0.011369 |  0.377279 | two-sided pooled z-test |
| Night frequency per assigned user   |   0.650129 |        0.746706 |        0.096577 |   0.06696  |    0.126193 |  0        | Welch t-test            |
| Night AOV per delivered night order | 474.543    |      475.536    |        0.993219 |  -4.18916  |    6.1756   |  0.707181 | Welch t-test            |
| Variable CM per assigned user       |  40.2984   |       27.8211   |      -12.4774   | -14.1554   |  -10.7993   |  0        | Welch t-test            |

### Novelty Curve: Weeks 1–8

|   week | week_start_ist   | week_end_ist_exclusive   | experiment_group   |   night_orders |   assigned_users |   night_orders_per_assigned_user |
|-------:|:-----------------|:-------------------------|:-------------------|---------------:|-----------------:|---------------------------------:|
|      1 | 2026-09-28       | 2026-10-05               | control            |           1659 |            20902 |                        0.0793704 |
|      1 | 2026-09-28       | 2026-10-05               | free_delivery      |           2287 |            21098 |                        0.108399  |
|      2 | 2026-10-05       | 2026-10-12               | control            |           1649 |            20902 |                        0.078892  |
|      2 | 2026-10-05       | 2026-10-12               | free_delivery      |           2117 |            21098 |                        0.100341  |
|      3 | 2026-10-12       | 2026-10-19               | control            |           1779 |            20902 |                        0.0851115 |
|      3 | 2026-10-12       | 2026-10-19               | free_delivery      |           2012 |            21098 |                        0.0953645 |
|      4 | 2026-10-19       | 2026-10-26               | control            |           1652 |            20902 |                        0.0790355 |
|      4 | 2026-10-19       | 2026-10-26               | free_delivery      |           1908 |            21098 |                        0.0904351 |
|      5 | 2026-10-26       | 2026-11-02               | control            |           1675 |            20902 |                        0.0801359 |
|      5 | 2026-10-26       | 2026-11-02               | free_delivery      |           1863 |            21098 |                        0.0883022 |
|      6 | 2026-11-02       | 2026-11-09               | control            |           1703 |            20902 |                        0.0814755 |
|      6 | 2026-11-02       | 2026-11-09               | free_delivery      |           1934 |            21098 |                        0.0916675 |
|      7 | 2026-11-09       | 2026-11-16               | control            |           1711 |            20902 |                        0.0818582 |
|      7 | 2026-11-09       | 2026-11-16               | free_delivery      |           1856 |            21098 |                        0.0879704 |
|      8 | 2026-11-16       | 2026-11-23               | control            |           1761 |            20902 |                        0.0842503 |
|      8 | 2026-11-16       | 2026-11-23               | free_delivery      |           1777 |            21098 |                        0.084226  |

## M5 — Dashboard and Public Reporting

- The Streamlit app is implemented in `app.py`; compact verified slices are under `outputs/dashboard_data/`.
- Local verification: Streamlit returned HTTP 200 at `http://127.0.0.1:8501`.
- Public Streamlit URL: https://zippto-night-owl-analysis-5ncy72jafr9ucrb3apppaya.streamlit.app/ (GET returned HTTP 200; browser rendering and incognito interaction were not verified).
- Public Report Doc URL: https://docs.google.com/document/d/1K78kE1vX0nSsfS2nztQjhCwH6rFwbIRgpLwe-hA1eWU/edit?usp=sharing (unauthenticated GET returned HTTP 401; public access is not verified).
- Ask-the-data is deterministic and grounded only in precomputed dashboard slices and the M1 audit JSON.
- Full reconciliation: `outputs/m5_dashboard_check.md`.

## Bonus #1 — Daytime Halo

| period   | experiment_group   |   assigned_users |   daytime_orders |   daytime_orders_per_assigned_user |
|:---------|:-------------------|-----------------:|-----------------:|-----------------------------------:|
| pre      | control            |            20902 |            71362 |                            3.41412 |
| pre      | free_delivery      |            21098 |            71893 |                            3.40757 |
| post     | control            |            20902 |            71512 |                            3.4213  |
| post     | free_delivery      |            21098 |            72871 |                            3.45393 |

Difference-in-difference: **0.039179 delivered daytime orders per assigned user**.

## Bonus #2 — 4-Week Night-Demand Forecast

| frequency   |   forecast_date | week_start_ist   |   predicted_night_orders |   pi95_low |   pi95_high |
|:------------|----------------:|:-----------------|-------------------------:|-----------:|------------:|
| weekly      |             nan | 2026-11-23       |                  3435.62 |    3085.9  |     3785.34 |
| weekly      |             nan | 2026-11-30       |                  3384.03 |    3034.31 |     3733.75 |
| weekly      |             nan | 2026-12-07       |                  3332.43 |    2982.71 |     3682.15 |
| weekly      |             nan | 2026-12-14       |                  3280.84 |    2931.12 |     3630.56 |

Forecast values are residual-based least-squares trend/weekday estimates with 95% prediction intervals.

## Bonus #3 — Ask the Data

- Implemented in the Streamlit dashboard.
- Grounded lookups: delivered orders, night share, Q10, Q11, Q12/lift, forecast, halo, night-enabled stores, and city net GMV.
- Unsupported questions return an explicit fallback rather than invented numbers.

## Figure Reconciliation

- M1: 316981 cleaned delivered orders; 3461 duplicate rows removed; 102224 UTC rows.
- M2: fixed cost INR 2060800.00; night CM INR -21.52; day CM INR 97.17.
- M3: night share 16.89%; on-time 80.31% night / 66.58% day.
- M4: frequency lift 14.85%; conversion 0.3531 percentage-point change; variable-CM difference INR -12.477387.
