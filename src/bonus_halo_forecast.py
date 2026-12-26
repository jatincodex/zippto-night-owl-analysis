#!/usr/bin/env python3
"""Daytime halo analysis and 4-week night-demand forecast."""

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


def welch(control: np.ndarray, treatment: np.ndarray) -> tuple[float, float, float, float]:
    diff = float(treatment.mean() - control.mean())
    test = stats.ttest_ind(treatment, control, equal_var=False)
    se = np.sqrt(treatment.var(ddof=1) / len(treatment) + control.var(ddof=1) / len(control))
    df_num = (treatment.var(ddof=1) / len(treatment) + control.var(ddof=1) / len(control)) ** 2
    df_den = (
        (treatment.var(ddof=1) / len(treatment)) ** 2 / (len(treatment) - 1)
        + (control.var(ddof=1) / len(control)) ** 2 / (len(control) - 1)
    )
    df = df_num / df_den
    crit = float(stats.t.ppf(0.975, df))
    return diff, diff - crit * se, diff + crit * se, float(test.pvalue)


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)

    orders = pd.read_csv(ROOT / "data" / "cleaned" / "orders_delivered.csv")
    assignments = pd.read_csv(ROOT / "experiment_assignment.csv")
    orders["created"] = pd.to_datetime(orders["created_at_ist"], utc=True).dt.tz_convert("Asia/Kolkata")
    orders["hour"] = orders["created"].dt.hour
    orders["is_night"] = orders["hour"].between(0, 3)
    orders["period"] = np.where(orders["created"] < LAUNCH, "pre", "post")
    orders["experiment_group"] = orders["customer_id"].map(
        assignments.set_index("customer_id")["experiment_group"]
    )

    assigned = assignments["customer_id"].unique()
    assigned_orders = orders.loc[
        orders["customer_id"].isin(assigned)
        & orders["period"].isin(["pre", "post"])
        & ~orders["is_night"]
    ].copy()

    halo_rows = []
    for period in ("pre", "post"):
        period_orders = assigned_orders.loc[assigned_orders["period"] == period]
        for group in ("control", "free_delivery"):
            group_orders = period_orders.loc[period_orders["experiment_group"] == group]
            assigned_users = int(
                (assignments["experiment_group"] == group).sum()
            )
            halo_rows.append(
                {
                    "period": period,
                    "experiment_group": group,
                    "assigned_users": assigned_users,
                    "daytime_orders": len(group_orders),
                    "daytime_orders_per_assigned_user": len(group_orders) / assigned_users,
                }
            )
    halo = pd.DataFrame(halo_rows)
    halo_pivot = halo.pivot(index="period", columns="experiment_group", values="daytime_orders_per_assigned_user")

    control_pre = float(halo_pivot.loc["pre", "control"])
    control_post = float(halo_pivot.loc["post", "control"])
    treatment_pre = float(halo_pivot.loc["pre", "free_delivery"])
    treatment_post = float(halo_pivot.loc["post", "free_delivery"])
    did = (treatment_post - treatment_pre) - (control_post - control_pre)

    halo.to_csv(OUTPUT / "bonus_halo.csv", index=False)
    (OUTPUT / "bonus_halo_notes.txt").write_text(
        "Daytime halo difference-in-difference (daytime orders per assigned user): "
        f"(free post - free pre) - (control post - control pre) = {did:.6f}\n",
        encoding="utf-8",
    )

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(["Pre", "Post"], [control_pre, control_post], marker="o", label="Control")
    ax.plot(["Pre", "Post"], [treatment_pre, treatment_post], marker="o", label="Free delivery")
    ax.set_ylabel("Daytime delivered orders per assigned user")
    ax.set_title("Bonus #1 daytime halo: pre/post by assignment")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHARTS / "bonus_daytime_halo.png", dpi=160)
    plt.close(fig)

    # Daily launch-period night demand used for a transparent trend + weekday forecast.
    launch_night = orders.loc[
        (orders["created"] >= LAUNCH)
        & orders["is_night"]
    ].copy()
    daily = (
        launch_night.groupby(launch_night["created"].dt.normalize())
        .size()
        .rename("night_orders")
        .sort_index()
    )
    full_index = pd.date_range(daily.index.min(), daily.index.max(), freq="D", tz="Asia/Kolkata")
    daily = daily.reindex(full_index, fill_value=0).rename_axis("date")
    daily_values = daily.to_numpy(dtype=float)
    x_hist = np.arange(len(daily), dtype=float)
    weekday = pd.get_dummies(daily.index.dayofweek, drop_first=True, dtype=float)
    design = np.column_stack(
        [np.ones(len(daily)), x_hist, weekday.to_numpy()]
    )
    fit = np.linalg.lstsq(design, daily_values, rcond=None)
    beta = fit[0]
    fitted = design @ beta
    residual = daily_values - fitted
    residual_se = np.sqrt(np.sum(residual**2) / max(len(residual) - design.shape[1], 1))

    observed_end = daily.index.max()
    horizon_dates = pd.date_range(observed_end + pd.Timedelta(days=1), periods=28, freq="D")
    x_future = np.arange(len(daily), len(daily) + 28, dtype=float)
    future_weekday = pd.get_dummies(horizon_dates.dayofweek, drop_first=True, dtype=float)
    future_design = np.column_stack(
        [np.ones(28), x_future, future_weekday.to_numpy()]
    )
    predicted = np.maximum(future_design @ beta, 0)
    lower = np.maximum(predicted - 1.96 * residual_se, 0)
    upper = predicted + 1.96 * residual_se

    forecast_rows = []
    for date, mean, lo, hi in zip(horizon_dates, predicted, lower, upper):
        forecast_rows.append(
            {
                "frequency": "daily",
                "forecast_date": date.date().isoformat(),
                "week_start_ist": date.to_period("W-SUN").start_time.date().isoformat(),
                "predicted_night_orders": round(float(mean), 2),
                "pi95_low": round(float(lo), 2),
                "pi95_high": round(float(hi), 2),
            }
        )

    daily_forecast = pd.DataFrame(forecast_rows)
    weekly = (
        daily_forecast.groupby("week_start_ist", sort=True)
        .agg(
            predicted_night_orders=("predicted_night_orders", "sum"),
            pi95_low=("pi95_low", "sum"),
            pi95_high=("pi95_high", "sum"),
        )
        .reset_index()
    )
    weekly.insert(0, "frequency", "weekly")
    weekly.insert(2, "forecast_date", "")
    forecast = pd.concat(
        [
            daily_forecast,
            weekly[
                ["frequency", "week_start_ist", "forecast_date", "predicted_night_orders", "pi95_low", "pi95_high"]
            ],
        ],
        ignore_index=True,
        sort=False,
    )
    forecast.to_csv(OUTPUT / "bonus_forecast_4w.csv", index=False)

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(daily.index.to_pydatetime(), daily_values, label="Observed", color="#777777")
    ax.plot(horizon_dates.to_pydatetime(), predicted, label="Forecast", color="#1f77b4")
    ax.fill_between(
        horizon_dates.to_pydatetime(),
        lower,
        upper,
        color="#1f77b4",
        alpha=0.2,
        label="95% prediction interval",
    )
    ax.set_title("4-week daily night-order demand forecast")
    ax.set_ylabel("Night delivered orders")
    ax.set_xlabel("IST date")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHARTS / "bonus_forecast_4w.png", dpi=160)
    plt.close(fig)

    with (OUTPUT / "m4_experiment_notes.md").open("a", encoding="utf-8") as output:
        output.write(
            "\n## Bonus halo and forecast notes\n"
            f"- Daytime halo DID (daytime delivered orders per assigned user): {did:.6f}.\n"
            "- Halo pre/post estimates use cleaned delivered orders, assignment status, and the 00:00–03:59 night exclusion.\n"
            "- Forecast is based on a least-squares trend plus weekday effects fitted on launch-period cleaned delivered night orders.\n"
            "- Prediction intervals are residual-based and assume the historical weekday/trend pattern persists.\n"
            "- Forecast uncertainty does not capture campaign shocks, supply constraints, promotion changes, or forecast-model misspecification.\n"
        )

    print(f"Daytime halo DID: {did:.6f}")
    print(f"Forecast output: {OUTPUT / 'bonus_forecast_4w.csv'}")
    print(f"Charts: {CHARTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
