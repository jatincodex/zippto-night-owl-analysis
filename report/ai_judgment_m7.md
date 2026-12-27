# M7 AI Judgment Log

## Where AI Helped

AI assisted with pipeline structure, SQL, unit-economics calculations, statistical test selection, dashboard construction, report assembly, and chart/export automation. It did not add data or substitute estimated values for source fields.

## Verification Standard

Every numerical result was checked against at least one independent source:

- Raw counts and hashes are checked against `outputs/m1_audit_report.json`.
- M2 formulas and fixed-cost totals are checked against `outputs/m2_margin_per_order.csv`, `outputs/m2_margin_by_hour_city.csv`, and `outputs/m2_margin_notes.md`.
- M3 figures are checked against `sql/m3_twelve_questions.sql` and `outputs/m3_answers_table.md`.
- M4 effects and intervals are checked against `outputs/m4_experiment_summary.csv`.
- M4 weekly values are checked against `outputs/m4_weekly_novelty.csv`.
- Bonus #1 and #2 values are checked against `outputs/bonus_halo.csv` and `outputs/bonus_forecast_4w.csv`.
- M5 dashboard values are checked against `outputs/dashboard_data/` and `outputs/m5_dashboard_check.md`.

## Concrete AI Errors Caught

- **City aliases:** an initial implementation risked counting unmapped aliases as unknown cities. The pipeline now maps all 13 observed raw spellings and verifies 0 order/store-city mismatches across the canonical four cities.
- **Refund IDs:** an early join could have linked refunds to delivered orders incorrectly. M1 checks confirmed **0** raw `REFUNDED`/`DELIVERED` shared `order_id` values, so refunds remain separate and negative.
- **Duplicate scope:** an initial 1,048 exact delivered-row result was recognized as only the exact-row measure, while the final business Q10 measure removes **3,461** equivalent delivered rows with repeated `order_id` values. Conflicting payload count is **0**.
- **Night-cost horizon:** a refund-only timestamp on 2026-11-23 incorrectly extended the original cost horizon beyond the eight-week delivered-order window. The verified window is 56 nights, 2026-09-28 through 2026-11-22 inclusive, with no delivered night orders on 2026-11-23.
- **Zero-order store-nights:** fixed costs are calculated across all 16 night-enabled stores for all 56 nights, totaling **INR 2,060,800.00**. The observed data has 0 zero-order store-nights in this window.
- **Timestamp and UTC mismatch:** UTC-versus-`legacy_pos` checks confirmed 102,224 UTC-stamped rows and 0 source/timestamp mismatches.
- **Percentage formatting:** an intermediate pass multiplied already-percentage values a second time. Reconciliation corrected night share to **16.89%**, on-time to **80.31%/66.58%**, repeat rate to **85.72%**, refund rates to **3.76%/1.68%**, and lift to **14.85%**.
- **Q12 denominator:** an initial result could have used converted users only. Final Q12 uses all **42,000** assigned users: 21,098 free-delivery and 20,902 control.
- **Novelty interpretation:** the dashboard and report preserve Week 1-to-Week 8 decay rather than extrapolating the first-week treatment lift: free delivery moves from 0.108399 to 0.084226 night orders per assigned user.
- **Fixed-cost rounding:** the final allocation distributes the exact **INR 2,060,800.00** in cents across qualifying night orders.

## Residual Judgments Requiring Human Review

- Naive `app` timestamps are assumed IST and naive `legacy_pos` timestamps UTC, even though M1 found explicit UTC/source consistency.
- Refund attribution remains uncertain because refund IDs do not match delivered order IDs.
- Daytime halo is descriptive DID rather than a randomized causal estimate.
- The four-week forecast is trend/weekday based and should not be treated as a capacity commitment.
- M4 variable CM excludes the fixed night-store allocation per the implemented per-assigned-user experiment metric.
