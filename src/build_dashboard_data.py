#!/usr/bin/env python3
"""Build compact precomputed Day 1-4 dashboard slices."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "dashboard_data"
OUT.mkdir(parents=True, exist_ok=True)
LAUNCH = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
POST_LAUNCH_END_EXCLUSIVE = pd.Timestamp("2026-11-23 00:00:00", tz="Asia/Kolkata")
POST_LAUNCH_NIGHTS = int((POST_LAUNCH_END_EXCLUSIVE - LAUNCH).days)


def read_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / name)


def write(frame: pd.DataFrame, name: str) -> None:
    frame.to_csv(OUT / f"{name}.csv", index=False)
    try:
        frame.to_parquet(OUT / f"{name}.parquet", index=False)
    except (ImportError, OSError, RuntimeError):
        parquet_status = "unavailable (local Parquet engine blocked)"
    else:
        parquet_status = "written"


def main() -> int:
    orders = pd.read_csv(ROOT / "data" / "cleaned" / "orders_delivered.csv")
    refunds = pd.read_csv(ROOT / "data" / "cleaned" / "refunds.csv")
    margin = pd.read_csv(ROOT / "outputs" / "m2_margin_per_order.csv")
    stores = pd.read_csv(ROOT / "stores.csv")
    assignments = pd.read_csv(ROOT / "experiment_assignment.csv")
    m1_counts = pd.read_csv(ROOT / "outputs" / "m1_before_after.csv")
    m4_summary = pd.read_csv(ROOT / "outputs" / "m4_experiment_summary.csv")
    m4_novelty = pd.read_csv(ROOT / "outputs" / "m4_weekly_novelty.csv")
    halo = pd.read_csv(ROOT / "outputs" / "bonus_halo.csv")
    forecast = pd.read_csv(ROOT / "outputs" / "bonus_forecast_4w.csv")
    audit = json.loads(
        (ROOT / "outputs" / "m1_audit_report.json").read_text(encoding="utf-8")
    )

    created = pd.to_datetime(orders["created_at_ist"], utc=True).dt.tz_convert("Asia/Kolkata")
    orders["created"] = created
    orders["hour"] = created.dt.hour
    orders["hour_band"] = np.where(orders["hour"].between(0, 3), "Night", "Day")
    orders["since_launch"] = created.ge(LAUNCH) & created.lt(POST_LAUNCH_END_EXCLUSIVE)
    orders["week"] = ((created.dt.normalize() - LAUNCH.normalize()).dt.days // 7 + 1).clip(lower=1)
    orders["week"] = orders["week"].where(orders["since_launch"], 0)
    refund_created = pd.to_datetime(refunds["created_at_ist"], utc=True).dt.tz_convert("Asia/Kolkata")
    refunds["since_launch"] = (
        refund_created.ge(LAUNCH) & refund_created.lt(POST_LAUNCH_END_EXCLUSIVE)
    )
    refunds["hour_band"] = np.where(refund_created.dt.hour.between(0, 3), "Night", "Day")
    refunds["week"] = ((refund_created.dt.normalize() - LAUNCH.normalize()).dt.days // 7 + 1).clip(lower=1)
    refunds["week"] = refunds["week"].where(refunds["since_launch"], 0)

    dimensions = [
        ("city", "city"),
        ("hour_band", "hour_band"),
        ("week", "week"),
    ]
    for name, column in dimensions:
        since = orders.loc[orders["since_launch"]].copy()
        grouped = since.groupby(column, dropna=False).agg(
            delivered_orders=("order_id", "size"),
            gmv=("gmv", "sum"),
            avg_gmv=("gmv", "mean"),
            night_orders=("is_night_ist", lambda s: int(s.astype(int).sum())),
        )
        grouped = grouped.reset_index()
        refunds_col = refunds.loc[refunds["since_launch"]].copy()
        if column in refunds_col.columns:
            refund_agg = refunds_col.groupby(column)["gmv"].sum().rename("refund_gmv")
            grouped = grouped.merge(refund_agg, left_on=column, right_index=True, how="left")
        else:
            grouped["refund_gmv"] = 0.0
        grouped["net_gmv"] = grouped["gmv"] + grouped["refund_gmv"].fillna(0)
        grouped["refund_gmv"] = grouped["refund_gmv"].fillna(0)
        write(grouped, f"kpi_{name}")

    # Experiment-group KPI slice is restricted to assigned users and night orders.
    assignment_group = assignments.set_index("customer_id")["experiment_group"]
    night_assigned = orders.loc[
        orders["since_launch"] & orders["is_night_ist"].astype(bool)
    ].copy()
    night_assigned["experiment_group"] = night_assigned["customer_id"].map(assignment_group)
    experiment = assignments[["customer_id", "experiment_group"]].copy()
    frequency = night_assigned.groupby("customer_id").size()
    experiment["night_orders"] = experiment["customer_id"].map(frequency).fillna(0)
    experiment["converted"] = experiment["night_orders"] > 0
    experiment_group = experiment.groupby("experiment_group").agg(
        assigned_users=("customer_id", "size"),
        night_orders=("night_orders", "sum"),
        converters=("converted", "sum"),
    ).reset_index()
    experiment_group["night_orders_per_assigned_user"] = (
        experiment_group["night_orders"] / experiment_group["assigned_users"]
    )
    experiment_group["conversion_rate"] = (
        experiment_group["converters"] / experiment_group["assigned_users"]
    )
    write(experiment_group, "kpi_experiment_group")

    margin["created"] = pd.to_datetime(margin["created_at_ist"], utc=True).dt.tz_convert("Asia/Kolkata")
    margin["since_launch"] = (
        margin["created"].ge(LAUNCH)
        & margin["created"].lt(POST_LAUNCH_END_EXCLUSIVE)
    )
    margin["week"] = ((margin["created"].dt.normalize() - LAUNCH.normalize()).dt.days // 7 + 1).clip(lower=1)
    margin["week"] = margin["week"].where(margin["since_launch"], 0)
    hourly = margin.groupby("hour_ist", as_index=False).agg(
        order_count=("order_id", "size"),
        gmv=("gmv", "sum"),
        net_revenue=("net_revenue", "sum"),
        rider_cost=("rider_cost", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        fixed_night_store_cost=("fixed_night_store_cost_allocated", "sum"),
        contribution_margin=("contribution_margin", "sum"),
    )
    write(hourly, "hourly_margin")

    store_city = (
        stores.groupby(["city", "store_id", "night_enabled"], as_index=False)
        .size()
        .rename(columns={"size": "store_count"})
    )
    write(store_city, "store_city")

    write(m1_counts, "m1_before_after")
    write(m4_novelty, "m4_novelty")
    write(m4_summary, "m4_summary")
    write(halo, "bonus_halo")
    write(forecast, "bonus_forecast")

    kpi_json = {
        "delivered_orders": int(len(orders)),
        "since_launch_delivered_orders": int(orders["since_launch"].sum()),
        "since_launch_night_orders": int(
            (orders["since_launch"] & orders["hour_band"].eq("Night")).sum()
        ),
        "since_launch_gmv": float(orders.loc[orders["since_launch"], "gmv"].sum()),
        "since_launch_refunds": float(
            refunds.loc[refunds["since_launch"], "gmv"].sum()
        ),
        "post_launch_nights": POST_LAUNCH_NIGHTS,
        "night_enabled_stores": int(
            stores["night_enabled"].astype(str).str.casefold().eq("true").sum()
        ),
        "assigned_users": int(len(assignments)),
        "q10_duplicate_order_rows_removed": int(
            audit["verification"]["q10_duplicate_order_rows_removed"]
        ),
        "q11_raw_utc_rows": int(audit["verification"]["q11_raw_utc_rows"]),
    }
    (OUT / "kpis.json").write_text(
        json.dumps(kpi_json, indent=2),
        encoding="utf-8",
    )

    manifest = {
        "night_definition": "00:00-03:59 Asia/Kolkata",
        "launch_definition": "2026-09-28 00:00:00 Asia/Kolkata",
        "post_launch_end_exclusive": "2026-11-23 00:00:00 Asia/Kolkata",
        "post_launch_nights": POST_LAUNCH_NIGHTS,
        "slices": sorted(
            path.name
            for path in OUT.glob("*")
            if path.is_file() and path.suffix in {".csv", ".json"}
        ),
        "source_row_counts": {
            "cleaned_delivered": int(len(orders)),
            "refunds": int(len(refunds)),
            "assigned_users": int(len(assignments)),
            "stores": int(len(stores)),
        },
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )
    print(f"Dashboard data: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
