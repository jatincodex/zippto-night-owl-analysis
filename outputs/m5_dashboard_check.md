# M5 dashboard check

## Reconciliation

| Source/check | Dashboard value | Verified value |
|---|---:|---:|
| M1 delivered cleaning base | 316981 | 316981 |
| M2/Q1 cleaned delivered orders | 316981 | 316981 |
| M2/Q3 since-launch night share | 16.89% | 16.89% |
| M2/Q6 night contribution margin/order | -21.52 | -21.52 |
| M2/Q6 day contribution margin/order | 97.17 | 97.17 |
| M2 fixed night-store cost | INR 2060800.00 | INR 2060800.00 |
| M2 night-cost window | 56 nights | 56 nights |
| M3/Q10 duplicate rows removed | 3461 | 3461 |
| M3/Q11 UTC rows | 102224 | 102224 |
| M4 assigned users | 42000 | 42000 |
| M4 control night orders/user | 0.650129 | 0.650129 |
| M4 free-delivery night orders/user | 0.746706 | 0.746706 |
| M4 lift | 14.85% | 14.85% |

City net-GMV ranking in the precomputed city slice is:
Bengaluru 32115195.63, Mumbai 29157537.18, Gurugram 17012412.82,
Hyderabad 16809838.76.

The hourly margin waterfall uses `m2_margin_per_order.csv`. The toggle
removes allocated fixed night-store cost from the displayed view when disabled;
the primary M2/M3 fixed-cost convention remains the default.

## Ask-the-data grounding

The deployment bundle under `outputs/dashboard_data/` contains only aggregated
CSV/JSON summaries. The chat tab answers only from those slices; Q10 and Q11
counts are copied into `kpis.json` by the checked data builder. No raw M1 audit
JSON or raw customer/order records are needed in the public deployment.

## Local incognito/public access

- Local Streamlit process: started and returned HTTP 200 on
  `http://127.0.0.1:8501`.
- The public Streamlit URL returned HTTP 200 to an unauthenticated GET on
  2026-12-27. The response did not contain the app title, so browser rendering
  and incognito interaction remain unverified.
- The public report Doc URL returned HTTP 401; enable link-view access and test
  it in an incognito browser before submission.

## Cutoff

The app displays a configurable submission-cutoff banner. The default
`SUBMISSION_CUTOFF` is `2026-12-26`; set it as an environment variable or
Streamlit secret in Community Cloud.
