# Zippto Night Owl dataset (v1.1)

## Submission Links

- GitHub Repository: https://github.com/jatincodex/zippto-night-owl-analysis
- Live Streamlit Dashboard: https://zippto-night-owl-analysis-5ncy72jafr9ucrb3apppaya.streamlit.app/
- Public Report Doc: https://docs.google.com/document/d/1K78kE1vX0nSsfS2nztQjhCwH6rFwbIRgpLwe-hA1eWU/edit?usp=sharing

India AI Open, Round 2, Data Analyst (Build).

- `orders.csv`: about 340,000 raw order rows over 16 weeks (from 3 August 2026), with promo codes, delivery fees, promised and delivered minutes, refunds (negative rows, status REFUNDED) and real-world mess: duplicates, city spellings, UTC and IST timestamps mixed (`source_system`), test orders.
- `customers.csv`, `stores.csv`, `riders.csv`: dimensions.
- `experiment_assignment.csv`: each customer's group (`free_delivery` or `control`) for the night free-delivery experiment.
- `cost_sheet.json`, `cost_rider_by_hour.csv`: margin, packaging, night store and rider costs.
- `questions.md`: the 12 business questions and the definitions to use.

v1.1 adds `questions.md` and this README. The data files are unchanged from v1.

> **Public repository note:** Raw source CSV/JSON files, cleaned data, and
> row-level outputs are intentionally excluded from Git. The compact aggregate
> dashboard bundle and consolidated report are published. Supply original data
> locally to rerun the analysis pipelines.

## M1: Data Quality & Audit

Run the reproducible, standard-library-only audit from the workspace root:

```powershell
python src\clean_m1.py
```

The pipeline reads the raw CSV/JSON inputs without editing them and writes:

- `outputs/m1_audit_report.json` — input row counts and SHA-256 hashes, audit
  findings, step counts, and the Q10/Q11 plus 16-week delivered-order checks.
- `outputs/m1_before_after.csv` — row counts immediately before and after each
  cleaning or audit step.
- `data/cleaned/orders_delivered.csv` — the non-test delivered-order base with
  canonical city and IST-derived fields. Repeated `order_id` records are
  removed only when their normalized transaction fields agree.
- `data/cleaned/refunds.csv` — non-test refunds retained separately, with an
  explicit delivered-order-ID match flag.

Generated clean CSVs are ignored by Git; raw source files and audit reports
remain untouched by the cleaner. The SQL staging checks are in
`sql/m1_checks.sql`. Timestamp assumptions and edge cases requiring human
confirmation are recorded in `outputs/ai_judgment_m1_notes.md`.

## M2/M3: Unit Economics and the 12 Business Questions

Run the reproducible standard-library-only M2/M3 pipeline:

```powershell
python src\unit_economics_m2.py
```

The pipeline uses the Day 1 cleaned delivered-order and refund CSVs plus the raw
cost and experiment inputs:

- `outputs/m2_margin_per_order.csv` — per-delivered-order net revenue, rider,
  packaging, allocated fixed night-store cost, and contribution margin.
- `outputs/m2_margin_by_hour_city.csv` — Night/Day and city margin aggregates.
- `outputs/m3_answers_table.md` — exact answers and exact SQL queries for Q1–Q12.
- `outputs/m2_margin_notes.md` — fixed-cost horizon/allocation and refund
  sensitivity for Q2, Q6, Q7, and Q9.
- `sql/m3_twelve_questions.sql` — M3 staging-table queries for Q1–Q12.

Fixed night-store cost uses 16 night-enabled stores across 56 nights from
2026-09-28 through 2026-11-22, inclusive (the end boundary is 2026-11-23
00:00 IST). The cost is allocated only to
since-launch night delivered orders, including the effect of store-nights with
no orders. Q12 counts all 42,000 assigned users as the denominator.

## M4 and bonus analyses

Run the experiment and halo/forecast deliverables:

```powershell
python src\experiment_m4.py
python src\bonus_halo_forecast.py
```

- `outputs/m4_experiment_summary.csv` — SRM, balance, conversion, frequency,
  AOV, and variable-CM lifts with 95% intervals and p-values.
- `outputs/m4_weekly_novelty.csv` — weeks 1–8 of the launch-period novelty curve.
- `outputs/bonus_halo.csv` — pre/post daytime halo by treatment and control.
- `outputs/bonus_forecast_4w.csv` — 28 daily and 4 weekly night-demand forecasts
  with 95% prediction intervals.
- `outputs/m4_experiment_notes.md` — experiment and validity caveats.
- `outputs/charts/` — clean PNG charts for M5/M6 reuse.

## M5 dashboard

Build the compact dashboard slices:

```powershell
python src\build_dashboard_data.py
```

Launch locally:

```powershell
streamlit run app.py
```

Day 4 deliverables:

- `app.py` — Streamlit dashboard with sidebar filters and grounded
  "Ask the data" lookup.
- `outputs/dashboard_data/` — compact CSV and, where supported, Parquet slices.
- `outputs/m5_dashboard_check.md` — M2/M3/M4 number reconciliation and access
  verification status.
- `.streamlit/config.toml` — Community Cloud server configuration.

## M6/M7 consolidated report

Generate the one-page CFO memo, AI judgment log, Markdown report, and PDF:

```powershell
python report\export_report.py
```

- `report/cfo_memo_1page.md` — Decision, three evidence points, and key risks.
- `report/ai_judgment_m7.md` — AI assistance, verification trail, and caught errors.
- `report/zippto_night_owl_report.md` — consolidated M1-M5 and bonus report.
- `report/zippto_night_owl_report.pdf` — PDF export of the consolidated report.

Set `SUBMISSION_CUTOFF=YYYY-MM-DD` in Streamlit secrets or environment variables
to control the post-cutoff disclaimer. The default cutoff is 2026-12-26.

## Submission links

- Public repository: https://github.com/jatincodex/zippto-night-owl-analysis
- Public PDF report: https://github.com/jatincodex/zippto-night-owl-analysis/blob/main/report/zippto_night_owl_report.pdf
- Markdown report: https://github.com/jatincodex/zippto-night-owl-analysis/blob/main/report/zippto_night_owl_report.md
- SQL: https://github.com/jatincodex/zippto-night-owl-analysis/tree/main/sql
- Dashboard source: https://github.com/jatincodex/zippto-night-owl-analysis/blob/main/app.py
