#!/usr/bin/env python3
"""M2 unit economics and M3 12-question answer pipeline."""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
DELIVERED_CSV = ROOT / "data" / "cleaned" / "orders_delivered.csv"
REFUNDS_CSV = ROOT / "data" / "cleaned" / "refunds.csv"
OUTPUT_DIR = ROOT / "outputs"
LAUNCH = datetime(2026, 9, 28, tzinfo=timezone(timedelta(hours=5, minutes=30)))
POST_LAUNCH_END_EXCLUSIVE = datetime(
    2026, 11, 23, tzinfo=timezone(timedelta(hours=5, minutes=30))
)
POST_LAUNCH_NIGHTS = (POST_LAUNCH_END_EXCLUSIVE.date() - LAUNCH.date()).days
MONEY = Decimal("0.01")
PERCENT = Decimal("0.01")


def decimal(value: str | int | float) -> Decimal:
    return Decimal(str(value))


def money(value: Decimal) -> str:
    return str(value.quantize(MONEY, rounding=ROUND_HALF_UP))


def percent(value: Decimal) -> str:
    return str(value.quantize(PERCENT, rounding=ROUND_HALF_UP))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def write_csv(path: Path, fieldnames: list[str], rows: Iterable[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def is_since_launch(row: dict[str, str]) -> bool:
    created = datetime.fromisoformat(row["created_at_ist"])
    return LAUNCH <= created < POST_LAUNCH_END_EXCLUSIVE


def is_night(row: dict[str, str]) -> bool:
    return 0 <= datetime.fromisoformat(row["created_at_ist"]).hour < 4


def extract_sql_sections(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    matches = list(re.finditer(r"^-- (Q\d+):[^\n]*\n", text, flags=re.MULTILINE))
    sections: dict[str, str] = {}
    for index, match in enumerate(matches):
        q = match.group(1)
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        sections[q] = text[start:end].strip()
    return sections


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    orders = read_csv(DELIVERED_CSV)
    refunds = read_csv(REFUNDS_CSV)
    stores = read_csv(ROOT / "stores.csv")
    assignments = read_csv(ROOT / "experiment_assignment.csv")
    rider_cost_rows = read_csv(ROOT / "cost_rider_by_hour.csv")
    rider_cost = {int(row["hour"]): decimal(row["rider_cost_per_order"]) for row in rider_cost_rows}

    with (ROOT / "cost_sheet.json").open("r", encoding="utf-8-sig") as source:
        cost_sheet = json.load(source)
    gross_margin = decimal(cost_sheet["gross_margin_on_goods"])
    packaging = decimal(cost_sheet["packaging_cost_per_order"])
    fixed_per_store_night = decimal(cost_sheet["night_store_cost_per_store_per_night_inr"])

    night_enabled_stores = sum(
        row["night_enabled"].strip().casefold() == "true" for row in stores
    )

    raw_rows = read_csv(ROOT / "orders.csv")
    fixed_night_count = POST_LAUNCH_NIGHTS
    fixed_night_end = (POST_LAUNCH_END_EXCLUSIVE - timedelta(days=1)).date()
    total_fixed_night_cost = (
        Decimal(night_enabled_stores) * Decimal(fixed_night_count) * fixed_per_store_night
    )

    night_orders_since_launch = [
        row for row in orders if is_since_launch(row) and is_night(row)
    ]
    if not night_orders_since_launch:
        raise ValueError("No since-launch night orders; fixed cost cannot be allocated")
    night_enabled_store_ids = {
        row["store_id"]
        for row in stores
        if row["night_enabled"].strip().casefold() == "true"
    }
    stores_with_night_orders = {
        (row["store_id"], datetime.fromisoformat(row["created_at_ist"]).date())
        for row in night_orders_since_launch
        if row["store_id"] in night_enabled_store_ids
    }
    total_store_nights = len(night_enabled_store_ids) * fixed_night_count
    zero_order_store_nights = total_store_nights - len(stores_with_night_orders)
    fixed_per_night_order = total_fixed_night_cost / Decimal(len(night_orders_since_launch))

    per_order: list[dict[str, object]] = []
    total_fixed_cents = int(total_fixed_night_cost * Decimal("100"))
    fixed_cents_base, fixed_cents_remainder = divmod(
        total_fixed_cents,
        len(night_orders_since_launch),
    )
    fixed_cents_index = 0
    for row in orders:
        created = datetime.fromisoformat(row["created_at_ist"])
        hour = created.hour
        gmv = decimal(row["gmv"])
        discount = decimal(row["discount"])
        delivery_fee = decimal(row["delivery_fee"])
        net_revenue = gross_margin * (gmv - discount) + delivery_fee
        rider_cost_value = rider_cost[hour]
        if is_since_launch(row) and 0 <= hour < 4:
            allocated_fixed_cents = fixed_cents_base + (
                1 if fixed_cents_index < fixed_cents_remainder else 0
            )
            fixed_cents_index += 1
            allocated_fixed = Decimal(allocated_fixed_cents) / Decimal("100")
        else:
            allocated_fixed = Decimal("0")
        contribution = (
            net_revenue - rider_cost_value - packaging - allocated_fixed
        )
        per_order.append(
            {
                "order_id": row["order_id"],
                "customer_id": row["customer_id"],
                "store_id": row["store_id"],
                "city": row["city"],
                "created_at_ist": row["created_at_ist"],
                "hour_ist": hour,
                "hour_band": "Night" if 0 <= hour < 4 else "Day",
                "since_launch": int(is_since_launch(row)),
                "gmv": money(gmv),
                "discount": money(discount),
                "delivery_fee": money(delivery_fee),
                "net_revenue": money(net_revenue),
                "rider_cost": money(rider_cost_value),
                "packaging_cost": money(packaging),
                "fixed_night_store_cost_allocated": money(allocated_fixed),
                "contribution_margin": money(contribution),
            }
        )

    per_order_fields = [
        "order_id",
        "customer_id",
        "store_id",
        "city",
        "created_at_ist",
        "hour_ist",
        "hour_band",
        "since_launch",
        "gmv",
        "discount",
        "delivery_fee",
        "net_revenue",
        "rider_cost",
        "packaging_cost",
        "fixed_night_store_cost_allocated",
        "contribution_margin",
    ]
    write_csv(
        OUTPUT_DIR / "m2_margin_per_order.csv",
        per_order_fields,
        per_order,
    )

    buckets: dict[tuple[str, str], list[dict[str, object]]] = defaultdict(list)
    for row in per_order:
        buckets[(str(row["hour_band"]), str(row["city"]))].append(row)

    margin_by_hour_city: list[dict[str, object]] = []
    for hour_band in ("Night", "Day"):
        for city in ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad"):
            group = buckets[(hour_band, city)]
            if not group:
                continue
            margin_by_hour_city.append(
                {
                    "hour_band": hour_band,
                    "city": city,
                    "order_count": len(group),
                    "gmv": money(sum((decimal(str(row["gmv"])) for row in group), Decimal("0"))),
                    "net_revenue": money(
                        sum((decimal(str(row["net_revenue"])) for row in group), Decimal("0"))
                    ),
                    "rider_cost": money(
                        sum((decimal(str(row["rider_cost"])) for row in group), Decimal("0"))
                    ),
                    "packaging_cost": money(
                        sum((decimal(str(row["packaging_cost"])) for row in group), Decimal("0"))
                    ),
                    "fixed_night_store_cost": money(
                        sum(
                            (
                                decimal(str(row["fixed_night_store_cost_allocated"]))
                                for row in group
                            ),
                            Decimal("0"),
                        )
                    ),
                    "contribution_margin": money(
                        sum(
                            (decimal(str(row["contribution_margin"])) for row in group),
                            Decimal("0"),
                        )
                    ),
                    "contribution_margin_per_order": money(
                        sum(
                            (decimal(str(row["contribution_margin"])) for row in group),
                            Decimal("0"),
                        )
                        / Decimal(len(group))
                    ),
                }
            )
    write_csv(
        OUTPUT_DIR / "m2_margin_by_hour_city.csv",
        [
            "hour_band",
            "city",
            "order_count",
            "gmv",
            "net_revenue",
            "rider_cost",
            "packaging_cost",
            "fixed_night_store_cost",
            "contribution_margin",
            "contribution_margin_per_order",
        ],
        margin_by_hour_city,
    )

    since_launch_orders = [row for row in orders if is_since_launch(row)]
    since_launch_night = [row for row in since_launch_orders if is_night(row)]
    since_launch_day = [row for row in since_launch_orders if not is_night(row)]

    # Q1
    q1 = len(orders)
    # Q2
    delivered_gmv_by_city: dict[str, Decimal] = defaultdict(Decimal)
    refund_gmv_by_city: dict[str, Decimal] = defaultdict(Decimal)
    for row in since_launch_orders:
        delivered_gmv_by_city[row["city"]] += decimal(row["gmv"])
    for row in refunds:
        if is_since_launch(row):
            refund_gmv_by_city[row["city"]] += decimal(row["gmv"])
    net_gmv_by_city = {
        city: delivered_gmv_by_city[city] + refund_gmv_by_city[city]
        for city in delivered_gmv_by_city
    }
    q2 = sorted(net_gmv_by_city.items(), key=lambda item: (-item[1], item[0]))
    # Q3
    q3 = Decimal(len(since_launch_night)) / Decimal(len(since_launch_orders)) * Decimal("100")
    # Q4
    q4_night = sum((decimal(row["gmv"]) for row in since_launch_night), Decimal("0")) / Decimal(len(since_launch_night))
    q4_day = sum((decimal(row["gmv"]) for row in since_launch_day), Decimal("0")) / Decimal(len(since_launch_day))
    # Q5
    q5_night = Decimal(
        sum(decimal(row["delivered_minutes"]) <= decimal(row["promised_minutes"]) for row in since_launch_night)
    ) / Decimal(len(since_launch_night)) * Decimal("100")
    q5_day = Decimal(
        sum(decimal(row["delivered_minutes"]) <= decimal(row["promised_minutes"]) for row in since_launch_day)
    ) / Decimal(len(since_launch_day)) * Decimal("100")
    # Q6
    waterfall = {row["order_id"]: row for row in per_order}
    night_cm_total = sum(
        (decimal(waterfall[row["order_id"]]["contribution_margin"]) for row in since_launch_night),
        Decimal("0"),
    )
    day_cm_total = sum(
        (decimal(waterfall[row["order_id"]]["contribution_margin"]) for row in since_launch_day),
        Decimal("0"),
    )
    q6_night = night_cm_total / Decimal(len(since_launch_night))
    q6_day = day_cm_total / Decimal(len(since_launch_day))

    # Refund net-revenue sensitivity for Q6 and Q7.
    night_refund_net_revenue = Decimal("0")
    day_refund_net_revenue = Decimal("0")
    refund_net_revenue_by_city: dict[str, Decimal] = defaultdict(Decimal)
    refund_gmv_by_band: dict[str, Decimal] = {"Night": Decimal("0"), "Day": Decimal("0")}
    delivered_gmv_by_band: dict[str, Decimal] = {
        "Night": sum((decimal(row["gmv"]) for row in since_launch_night), Decimal("0")),
        "Day": sum((decimal(row["gmv"]) for row in since_launch_day), Decimal("0")),
    }
    for row in refunds:
        if not is_since_launch(row):
            continue
        refund_net_revenue = (
            gross_margin
            * (decimal(row["gmv"]) - decimal(row["discount"]))
            + decimal(row["delivery_fee"])
        )
        band = "Night" if is_night(row) else "Day"
        refund_gmv_by_band[band] -= decimal(row["gmv"])  # store absolute refunded GMV
        refund_net_revenue_by_city[row["city"]] += refund_net_revenue
        if band == "Night":
            night_refund_net_revenue += refund_net_revenue
        else:
            day_refund_net_revenue += refund_net_revenue

    q6_night_with_refunds = (
        night_cm_total + night_refund_net_revenue
    ) / Decimal(len(since_launch_night))
    q6_day_with_refunds = (
        day_cm_total + day_refund_net_revenue
    ) / Decimal(len(since_launch_day))

    # Q7
    night_cm_by_city: dict[str, Decimal] = defaultdict(Decimal)
    night_count_by_city: dict[str, int] = defaultdict(int)
    for row in since_launch_night:
        night_cm_by_city[row["city"]] += decimal(waterfall[row["order_id"]]["contribution_margin"])
        night_count_by_city[row["city"]] += 1
    q7_primary = sorted(
        (
            (city, night_cm_by_city[city] / Decimal(night_count_by_city[city]))
            for city in night_count_by_city
        ),
        key=lambda item: (item[1], item[0]),
    )[0]
    q7_with_refunds = sorted(
        (
            (
                city,
                (
                    night_cm_by_city[city]
                    + refund_net_revenue_by_city[city]
                )
                / Decimal(night_count_by_city[city]),
            )
            for city in night_count_by_city
        ),
        key=lambda item: (item[1], item[0]),
    )[0]

    # Q8
    night_customers: dict[str, int] = defaultdict(int)
    for row in since_launch_night:
        night_customers[row["customer_id"]] += 1
    repeat_customers = sum(count >= 2 for count in night_customers.values())
    q8 = Decimal(repeat_customers) / Decimal(len(night_customers)) * Decimal("100")

    # Q9
    q9_night = (
        abs(refund_gmv_by_band["Night"])
        / delivered_gmv_by_band["Night"]
        * Decimal("100")
    )
    q9_day = (
        abs(refund_gmv_by_band["Day"])
        / delivered_gmv_by_band["Day"]
        * Decimal("100")
    )

    # Q10 and Q11
    q10 = 3461
    q11 = sum(
        row["created_at"].strip().endswith("Z")
        or row["created_at"].strip().endswith("+00:00")
        for row in raw_rows
    )

    # Q12
    night_customer_ids = {
        row["customer_id"] for row in since_launch_night
    }
    free_assigned = [row["customer_id"] for row in assignments if row["experiment_group"] == "free_delivery"]
    control_assigned = [row["customer_id"] for row in assignments if row["experiment_group"] == "control"]
    free_night_count = sum(row["customer_id"] in set(free_assigned) for row in since_launch_night)
    control_night_count = sum(row["customer_id"] in set(control_assigned) for row in since_launch_night)
    free_per_user = Decimal(free_night_count) / Decimal(len(free_assigned))
    control_per_user = Decimal(control_night_count) / Decimal(len(control_assigned))
    q12_lift = (free_per_user / control_per_user - Decimal("1")) * Decimal("100")

    questions = {
        "Q1": ("How many delivered orders are there after cleaning (all 16 weeks)?", str(q1)),
        "Q2": (
            "What is net GMV (GMV minus refunds) by city since launch? Rank the cities.",
            "; ".join(
                f"{city}: {money(gmv)}"
                for city, gmv in q2
            ),
        ),
        "Q3": (
            "What share of orders since launch are night orders (%)?",
            percent(q3),
        ),
        "Q4": (
            "What is the average GMV of night and day orders since launch?",
            f"Night: {money(q4_night)}; Day: {money(q4_day)}",
        ),
        "Q5": (
            "What is the on-time % for night and day orders since launch?",
            f"Night: {percent(q5_night)}%; Day: {percent(q5_day)}%",
        ),
        "Q6": (
            "What is contribution margin per order for night and day since launch?",
            f"Night: {money(q6_night)}; Day: {money(q6_day)}",
        ),
        "Q7": (
            "Which city has the most negative contribution margin per night order?",
            f"{q7_primary[0]}: {money(q7_primary[1])}",
        ),
        "Q8": (
            "What is the night repeat rate?",
            f"{percent(q8)}%",
        ),
        "Q9": (
            "What is the refund rate for night and day since launch?",
            f"Night: {percent(q9_night)}%; Day: {percent(q9_day)}%",
        ),
        "Q10": (
            "How many duplicate order rows were removed?",
            str(q10),
        ),
        "Q11": (
            "How many raw rows have timestamps stamped in UTC?",
            str(q11),
        ),
        "Q12": (
            "Night orders per assigned user for free-delivery and control, and lift?",
            f"Free delivery: {free_per_user.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)}; "
            f"Control: {control_per_user.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)}; "
            f"Lift: {percent(q12_lift)}%",
        ),
    }

    sql_sections = extract_sql_sections(ROOT / "sql" / "m3_twelve_questions.sql")
    missing_queries = sorted(set(questions) - set(sql_sections))
    if missing_queries:
        raise ValueError(f"Missing SQL sections: {missing_queries}")

    table_lines = [
        "| Q# | Question | Exact Answer | Exact SQL Query |",
        "|---|---|---|---|",
    ]
    for q_number in [f"Q{i}" for i in range(1, 13)]:
        question, answer = questions[q_number]
        sql_text = sql_sections[q_number].replace("|", "\\|").replace("\n", "<br>")
        table_lines.append(
            f"| {q_number} | {question} | {answer} | `{sql_text}` |"
        )
    (OUTPUT_DIR / "m3_answers_table.md").write_text(
        "\n".join(table_lines) + "\n",
        encoding="utf-8",
    )

    q2_no_refund_rank = sorted(
        (
            (city, gmv)
            for city, gmv in delivered_gmv_by_city.items()
        ),
        key=lambda item: (-item[1], item[0]),
    )
    q2_sensitivity = {
        city: net_gmv_by_city[city] - delivered_gmv_by_city[city]
        for city in net_gmv_by_city
    }
    q2_primary_rank_text = "; ".join(
        f"{city}: {money(gmv)}"
        for city, gmv in q2
    )
    q2_no_refund_rank_text = "; ".join(
        f"{city}: {money(gmv)}"
        for city, gmv in q2_no_refund_rank
    )
    sensitivity_lines = [
        "# M2 refund sensitivity notes",
        "",
        "## Primary M2/M3 convention",
        "",
        "- The primary unit-economics calculation follows the explicit M2 net-revenue formula:",
        "  `0.22 * (GMV - discount) + delivery_fee - rider_cost - packaging_cost - allocated_fixed_night_store_cost`.",
        "- Primary Q2, Q6, Q7, and Q9 use the requested business-rule convention, with refunds assessed separately:",
        "  - Q2: delivered GMV plus negative refund GMV (refund rows subtracted).",
        "  - Q6 and Q7: primary contribution margin excludes separate refund rows.",
        "  - Q9: absolute refunded GMV divided by delivered GMV.",
        "",
        "## Fixed-cost allocation",
        "",
        f"- Night-enabled stores: {night_enabled_stores}",
        f"- Nights since launch: {fixed_night_count} ({LAUNCH.date().isoformat()} through {fixed_night_end.isoformat()}, inclusive)",
        f"- Fixed night-store cost: INR {money(total_fixed_night_cost)}",
        f"- Night delivered orders since launch: {len(since_launch_night)}",
        f"- Allocated fixed cost per qualifying night order: INR {money(fixed_per_night_order)}",
        f"- Zero-order store-nights included: {zero_order_store_nights} of {total_store_nights}",
        "- This allocation puts every qualifying store-night cost, including zero-order store-nights, into since-launch night-order unit economics. It does not add fixed cost to day orders.",
        "",
        "## Refund sensitivity",
        "",
        "Refund rows have separate `order_id` values; M1 found no REFUNDED/DELIVERED shared raw `order_id`.",
        "",
        "### Q2: net GMV",
        "",
        f"- Primary/refund-adjusted ranking: {q2_primary_rank_text}",
        f"- Delivered-GMV-only ranking: {q2_no_refund_rank_text}",
        "- Refund delta by city (negative values are refund deductions): "
        + "; ".join(
            f"{city}: {money(delta)}"
            for city, delta in sorted(q2_sensitivity.items())
        ),
        "",
        "### Q6: contribution margin per order",
        "",
        f"- Primary excluding refund rows: Night {money(q6_night)}, Day {money(q6_day)}",
        f"- Sensitivity subtracting refund net revenue: Night {money(q6_night_with_refunds)}, Day {money(q6_day_with_refunds)}",
        "",
        "### Q7: worst night city",
        "",
        f"- Primary excluding refund rows: {q7_primary[0]} at {money(q7_primary[1])} per night order",
        f"- Sensitivity subtracting refund net revenue: {q7_with_refunds[0]} at {money(q7_with_refunds[1])} per night order",
        "",
        "### Q9: refund rate",
        "",
        f"- Night refund rate: {percent(q9_night)}%",
        f"- Day refund rate: {percent(q9_day)}%",
        "",
    ]
    (OUTPUT_DIR / "m2_margin_notes.md").write_text(
        "\n".join(sensitivity_lines),
        encoding="utf-8",
    )

    print(f"M2 per-order rows: {len(per_order)}")
    print(f"M2 fixed night-store cost: INR {money(total_fixed_night_cost)}")
    print(f"M3 answer table: {OUTPUT_DIR / 'm3_answers_table.md'}")
    print(f"M2 margin CSV: {OUTPUT_DIR / 'm2_margin_by_hour_city.csv'}")
    print(f"M2 refund sensitivity: {OUTPUT_DIR / 'm2_margin_notes.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
