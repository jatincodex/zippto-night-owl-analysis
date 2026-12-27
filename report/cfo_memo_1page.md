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
