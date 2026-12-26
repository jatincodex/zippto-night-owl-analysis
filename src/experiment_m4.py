#!/usr/bin/env python3
"""M4 experiment readout for the Zippto night-delivery experiment."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats


ROOT = Path(__file__).resolve().parents[1]
LAUNCH = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
OUTPUT = ROOT / "outputs"
CHARTS = OUTPUT / "charts"
RNG = np.random.default_rng(20260928)


def welch_result(control: np.ndarray, treatment: np.ndarray) -> tuple[float, float, float, str]:
    control = control.astype(float)
    treatment = treatment.astype(float)
    diff = float(treatment.mean() - control.mean())
    result = stats.ttest_ind(treatment, control, equal_var=False, alternative="two-sided")
    se = np.sqrt(treatment.var(ddof=1) / len(treatment) + control.var(ddof=1) / len(control))
    df_num = (treatment.var(ddof=1) / len(treatment) + control.var(ddof=1) / len(control)) ** 2
    df_den = (
        (treatment.var(ddof=1) / len(treatment)) ** 2 / (len(treatment) - 1)
        + (control.var(ddof=1) / len(control)) ** 2 / (len(control) - 1)
    )
    df = df_num / df_den
    tcrit = float(stats.t.ppf(0.975, df))
    return diff, diff - tcrit * se, diff + tcrit * se, float(result.pvalue)


def write_csv(path: Path, frame: pd.DataFrame) -> None:
    frame.to_csv(path, index=False, encoding="utf-8")


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)

    orders = pd.read_csv(ROOT / "data" / "cleaned" / "orders_delivered.csv")
    assignments = pd.read_csv(ROOT / "experiment_assignment.csv")
    customers = pd.read_csv(ROOT / "customers.csv")
    rider_cost = pd.read_csv(ROOT / "cost_rider_by_hour.csv")
    with (ROOT / "cost_sheet.json").open("r", encoding="utf-8-sig") as source:
        costs = json.load(source)

    orders["created"] = pd.to_datetime(orders["created_at_ist"], utc=True).dt.tz_convert("Asia/Kolkata")
    orders["hour"] = orders["created"].dt.hour
    orders["is_night"] = orders["hour"].between(0, 3)
    orders["since_launch"] = orders["created"] >= LAUNCH
    night_orders = orders.loc[orders["since_launch"] & orders["is_night"]].copy()

    assignment_by_customer = assignments.set_index("customer_id")["experiment_group"]
    customers["experiment_group"] = customers["customer_id"].map(assignment_by_customer)
    customer_balance = customers.dropna(subset=["experiment_group"]).copy()

    # Assignment-level vectors, so every assigned user contributes, including 0 orders.
    assignments = assignments.copy()
    assignments["frequency"] = assignments["customer_id"].map(
        night_orders.groupby("customer_id").size()
    ).fillna(0)
    assignments["converted"] = assignments["frequency"] > 0

    assignments["variable_cm"] = 0.0
    net_revenue = (
        float(costs["gross_margin_on_goods"])
        * (night_orders["gmv"].astype(float) - night_orders["discount"].astype(float))
        + night_orders["delivery_fee"].astype(float)
    )
    rider_map = rider_cost.set_index("hour")["rider_cost_per_order"].astype(float)
    variable_margin = net_revenue - night_orders["hour"].map(rider_map) - float(costs["packaging_cost_per_order"])
    assigned_margin = (
        pd.DataFrame(
            {
                "customer_id": night_orders["customer_id"],
                "variable_margin": variable_margin,
            }
        )
        .groupby("customer_id")["variable_margin"]
        .sum()
    )
    assignments["variable_cm"] = assignments["customer_id"].map(assigned_margin).fillna(0)

    treatment_name = "free_delivery"
    control_name = "control"
    treatment = assignments.loc[assignments["experiment_group"] == treatment_name]
    control = assignments.loc[assignments["experiment_group"] == control_name]

    # SRM check.
    observed = np.array([len(control), len(treatment)])
    srm = stats.chisquare(observed, f_exp=np.array([len(assignments) / 2, len(assignments) / 2]))

    # Balance: city distribution and signup month distribution.
    balance_rows = []
    for characteristic, series_name in (
        ("city", "city"),
        ("signup_month", "signup_month"),
    ):
        if characteristic == "signup_month":
            customer_balance["signup_month"] = pd.to_datetime(
                customer_balance["signup_date"], errors="coerce"
            ).dt.to_period("M").astype(str)
        table = pd.crosstab(customer_balance[characteristic], customer_balance["experiment_group"])
        chi = stats.chi2_contingency(table, correction=False)
        balance_rows.append(
            {
                "metric": f"Balance: {characteristic}",
                "control": "",
                "free_delivery": "",
                "absolute_lift": "",
                "relative_lift_pct": "",
                "ci95_low": "",
                "ci95_high": "",
                "p_value": f"{chi.pvalue:.8f}",
                "method": "chi-square contingency",
                "n_control": len(control),
                "n_free_delivery": len(treatment),
            }
        )

    summary_rows = []

    def add_summary(
        metric: str,
        control_value: float,
        treatment_value: float,
        diff: float,
        ci_low: float,
        ci_high: float,
        p_value: float,
        method: str,
    ) -> None:
        relative = np.nan if control_value == 0 else diff / abs(control_value) * 100
        summary_rows.append(
            {
                "metric": metric,
                "control": f"{control_value:.6f}",
                "free_delivery": f"{treatment_value:.6f}",
                "absolute_lift": f"{diff:.6f}",
                "relative_lift_pct": "" if not np.isfinite(relative) else f"{relative:.6f}",
                "ci95_low": f"{ci_low:.6f}",
                "ci95_high": f"{ci_high:.6f}",
                "p_value": f"{p_value:.8f}",
                "method": method,
                "n_control": len(control),
                "n_free_delivery": len(treatment),
            }
        )

    # Conversion z-test.
    c_count = int(control["converted"].sum())
    t_count = int(treatment["converted"].sum())
    c_n = len(control)
    t_n = len(treatment)
    c_p = c_count / c_n
    t_p = t_count / t_n
    pooled = (c_count + t_count) / (c_n + t_n)
    z = (t_p - c_p) / np.sqrt(pooled * (1 - pooled) * (1 / c_n + 1 / t_n))
    p_z = float(2 * stats.norm.sf(abs(z)))
    diff_p = t_p - c_p
    se_unpooled = np.sqrt(c_p * (1 - c_p) / c_n + t_p * (1 - t_p) / t_n)
    add_summary(
        "Night conversion (>=1 night order)",
        c_p,
        t_p,
        diff_p,
        diff_p - 1.96 * se_unpooled,
        diff_p + 1.96 * se_unpooled,
        p_z,
        "two-sided pooled z-test",
    )

    # Frequency per all assigned users.
    diff, low, high, p = welch_result(control["frequency"].to_numpy(), treatment["frequency"].to_numpy())
    add_summary(
        "Night frequency per assigned user",
        float(control["frequency"].mean()),
        float(treatment["frequency"].mean()),
        diff,
        low,
        high,
        p,
        "Welch t-test",
    )

    # AOV among night delivered orders.
    aov_control = night_orders.loc[
        night_orders["customer_id"].isin(control["customer_id"]),
        "gmv",
    ].astype(float).to_numpy()
    aov_treatment = night_orders.loc[
        night_orders["customer_id"].isin(treatment["customer_id"]),
        "gmv",
    ].astype(float).to_numpy()
    diff, low, high, p = welch_result(aov_control, aov_treatment)
    add_summary(
        "Night AOV per delivered night order",
        float(aov_control.mean()),
        float(aov_treatment.mean()),
        diff,
        low,
        high,
        p,
        "Welch t-test",
    )

    # Variable CM per all assigned users.
    diff, low, high, p = welch_result(
        control["variable_cm"].to_numpy(),
        treatment["variable_cm"].to_numpy(),
    )
    add_summary(
        "Variable CM per assigned user",
        float(control["variable_cm"].mean()),
        float(treatment["variable_cm"].mean()),
        diff,
        low,
        high,
        p,
        "Welch t-test",
    )

    summary_rows.insert(
        0,
        {
            "metric": "SRM assignment split",
            "control": str(len(control)),
            "free_delivery": str(len(treatment)),
            "absolute_lift": "",
            "relative_lift_pct": "",
            "ci95_low": "",
            "ci95_high": "",
            "p_value": f"{float(srm.pvalue):.8f}",
            "method": "chi-square goodness-of-fit",
            "n_control": len(control),
            "n_free_delivery": len(treatment),
        },
    )
    summary_rows.extend(balance_rows)
    summary = pd.DataFrame(summary_rows)
    write_csv(OUTPUT / "m4_experiment_summary.csv", summary)

    # Eight-week novelty curve.
    novelty_rows = []
    for week in range(1, 9):
        start = LAUNCH + pd.Timedelta(days=7 * (week - 1))
        end = start + pd.Timedelta(days=7)
        weekly = night_orders[
            night_orders["created"].ge(start) & night_orders["created"].lt(end)
        ]
        weekly["experiment_group"] = weekly["customer_id"].map(assignment_by_customer)
        for group in (control_name, treatment_name):
            assigned_n = int(assignments.loc[assignments["experiment_group"] == group].shape[0])
            count = int((weekly["experiment_group"] == group).sum())
            novelty_rows.append(
                {
                    "week": week,
                    "week_start_ist": start.date().isoformat(),
                    "week_end_ist_exclusive": end.date().isoformat(),
                    "experiment_group": group,
                    "night_orders": count,
                    "assigned_users": assigned_n,
                    "night_orders_per_assigned_user": count / assigned_n,
                }
            )
    novelty = pd.DataFrame(novelty_rows)
    write_csv(OUTPUT / "m4_weekly_novelty.csv", novelty)

    # Charts.
    fig, ax = plt.subplots(figsize=(8, 5))
    plot_rows = summary.loc[
        summary["metric"].isin(
            [
                "Night conversion (>=1 night order)",
                "Night frequency per assigned user",
                "Night AOV per delivered night order",
                "Variable CM per assigned user",
            ]
        )
    ].copy()
    labels = plot_rows["metric"]
    effects = plot_rows["absolute_lift"].astype(float)
    x = np.arange(len(labels))
    ax.bar(x, effects)
    ax.axhline(0, color="black", linewidth=1)
    ax.set_xticks(x, labels, rotation=25, ha="right")
    ax.set_ylabel("Treatment minus control")
    ax.set_title("M4 experiment lifts")
    fig.tight_layout()
    fig.savefig(CHARTS / "m4_experiment_lifts.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    pivot = novelty.pivot(index="week", columns="experiment_group", values="night_orders_per_assigned_user")
    ax.plot(pivot.index, pivot[control_name], marker="o", label="Control")
    ax.plot(pivot.index, pivot[treatment_name], marker="o", label="Free delivery")
    ax.set_xlabel("Experiment week")
    ax.set_ylabel("Night orders per assigned user")
    ax.set_title("M4 weekly novelty curve")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHARTS / "m4_weekly_novelty.png", dpi=160)
    plt.close(fig)

    with (OUTPUT / "m4_experiment_notes.md").open("w", encoding="utf-8") as output:
        output.write(
            "# M4 experiment notes\n\n"
            "- Denominator rule: every row in experiment_assignment.csv is retained, including users with no night orders.\n"
            "- Conversion uses at least one since-launch night delivered order. Frequency, AOV, and variable CM use the cleaned delivered-order base.\n"
            "- Variable CM is 22% of (GMV - discount) + delivery fee - rider cost at IST hour - INR 7 packaging. Fixed night-store cost is not assigned as a per-user experiment result.\n"
            "- The SRM check compares observed assignment counts with a 50/50 allocation. Balance is checked with city and signup-month chi-square tests.\n"
            "- Novelty/learning, seasonality, marketing spillover, and cohort maturity may affect the weekly curve after launch.\n"
            "- No REFUNDED/DELIVERED shared order_id was observed by M1, so refunds are not imputed into delivered-order AOV or variable-CM metrics.\n"
            "- Assignment balance or SRM caveats should be resolved before interpreting treatment effects causally.\n"
            "- Welch tests use unequal variances; conversion uses a pooled two-sided z-test; 95% conversion intervals are unpooled normal intervals.\n"
        )

    print(f"M4 summary: {OUTPUT / 'm4_experiment_summary.csv'}")
    print(f"M4 novelty: {OUTPUT / 'm4_weekly_novelty.csv'}")
    print(f"M4 notes: {OUTPUT / 'm4_experiment_notes.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
