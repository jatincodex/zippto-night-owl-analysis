# M2 refund sensitivity notes

## Primary M2/M3 convention

- The primary unit-economics calculation follows the explicit M2 net-revenue formula:
  `0.22 * (GMV - discount) + delivery_fee - rider_cost - packaging_cost - allocated_fixed_night_store_cost`.
- Primary Q2, Q6, Q7, and Q9 use the requested business-rule convention, with refunds assessed separately:
  - Q2: delivered GMV plus negative refund GMV (refund rows subtracted).
  - Q6 and Q7: primary contribution margin excludes separate refund rows.
  - Q9: absolute refunded GMV divided by delivered GMV.

## Fixed-cost allocation

- Night-enabled stores: 16
- Nights since launch: 56 (2026-09-28 through 2026-11-22, inclusive)
- Fixed night-store cost: INR 2060800.00
- Night delivered orders since launch: 29343
- Allocated fixed cost per qualifying night order: INR 70.23
- Zero-order store-nights included: 0 of 896
- This allocation puts every qualifying store-night cost, including zero-order store-nights, into since-launch night-order unit economics. It does not add fixed cost to day orders.

## Refund sensitivity

Refund rows have separate `order_id` values; M1 found no REFUNDED/DELIVERED shared raw `order_id`.

### Q2: net GMV

- Primary/refund-adjusted ranking: Bengaluru: 32115195.63; Mumbai: 29157537.18; Gurugram: 17012412.82; Hyderabad: 16809838.76
- Delivered-GMV-only ranking: Bengaluru: 32768928.70; Mumbai: 29750190.00; Gurugram: 17351666.92; Hyderabad: 17133019.82
- Refund delta by city (negative values are refund deductions): Bengaluru: -653733.07; Gurugram: -339254.10; Hyderabad: -323181.06; Mumbai: -592652.82

### Q6: contribution margin per order

- Primary excluding refund rows: Night -21.52, Day 97.17
- Sensitivity subtracting refund net revenue: Night -25.37, Day 95.05

### Q7: worst night city

- Primary excluding refund rows: Gurugram at -22.55 per night order
- Sensitivity subtracting refund net revenue: Gurugram at -36.79 per night order

### Q9: refund rate

- Night refund rate: 3.68%
- Day refund rate: 1.68%
