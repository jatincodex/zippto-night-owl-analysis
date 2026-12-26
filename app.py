#!/usr/bin/env python3
"""Zippto Night Owl Streamlit dashboard."""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "outputs" / "dashboard_data"
LAUNCH = pd.Timestamp("2026-09-28 00:00:00", tz="Asia/Kolkata")
CUTOFF = os.getenv("SUBMISSION_CUTOFF", "2026-12-31")

st.set_page_config(
    page_title="Zippto Night Owl",
    page_icon=":owl:",
    layout="wide",
)


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{name}.csv")


@st.cache_data
def load_data() -> dict[str, pd.DataFrame]:
    return {
        "kpi_city": read("kpi_city"),
        "kpi_hour_band": read("kpi_hour_band"),
        "kpi_week": read("kpi_week"),
        "kpi_experiment_group": read("kpi_experiment_group"),
        "hourly_margin": read("hourly_margin"),
        "m1_counts": read("m1_before_after"),
        "m4_novelty": read("m4_novelty"),
        "m4_summary": read("m4_summary"),
        "halo": read("bonus_halo"),
        "forecast": read("bonus_forecast"),
        "store_city": read("store_city"),
    }


def cutoff_banner() -> None:
    try:
        cutoff_date = date.fromisoformat(CUTOFF)
    except ValueError:
        cutoff_date = date(2026, 12, 31)
    if date.today() > cutoff_date:
        st.error(
            "Submission cutoff notice: this public deployment is being viewed after "
            f"{cutoff_date.isoformat()}. Results are provided for portfolio/review use "
            "and should not be represented as a new submission."
        )
    else:
        st.info(
            f"Submission cutoff: {cutoff_date.isoformat()}. "
            "This dashboard is grounded on precomputed M1-M4 summaries."
        )


cutoff_banner()
st.title("Zippto Night Owl")
st.caption("Night = 00:00–03:59 IST | Since launch = 2026-09-28 00:00 IST")

data = load_data()
with (DATA / "kpis.json").open("r", encoding="utf-8") as source:
    kpis = json.load(source)

st.sidebar.header("Filters")
cities = ["All"] + sorted(data["kpi_city"]["city"].dropna().unique().tolist())
city = st.sidebar.selectbox("City", cities)
hour_bands = ["All"] + sorted(data["kpi_hour_band"]["hour_band"].dropna().unique().tolist())
hour_band = st.sidebar.selectbox("Hour band", hour_bands)
week_values = ["All"] + [str(v) for v in sorted(data["kpi_week"]["week"].dropna().unique().tolist())]
week = st.sidebar.selectbox("Launch week", week_values)
experiment_groups = ["All"] + sorted(
    data["kpi_experiment_group"]["experiment_group"].dropna().unique().tolist()
)
experiment_group = st.sidebar.selectbox("Experiment group", experiment_groups)

tab_overview, tab_margin, tab_experiment, tab_forecast, tab_drilldown, tab_chat = st.tabs(
    ["Overview", "Margins", "Experiment", "Forecast", "Drill-down", "Ask the data"]
)

city_df = data["kpi_city"].copy()
if city != "All":
    city_df = city_df.loc[city_df["city"] == city]
hour_df = data["kpi_hour_band"].copy()
if hour_band != "All":
    hour_df = hour_df.loc[hour_df["hour_band"] == hour_band]
week_df = data["kpi_week"].copy()
if week != "All":
    week_df = week_df.loc[week_df["week"].astype(int) == int(week)]

with tab_overview:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Delivered orders", f"{int(kpis['delivered_orders']):,}")
    c2.metric("Since-launch orders", f"{int(kpis['since_launch_delivered_orders']):,}")
    c3.metric("Since-launch GMV", f"INR {kpis['since_launch_gmv']:,.2f}")
    c4.metric("Assigned users", f"{int(kpis['assigned_users']):,}")

    st.subheader("KPIs by city")
    st.dataframe(
        city_df.sort_values("net_gmv", ascending=False),
        use_container_width=True,
        hide_index=True,
    )
    st.subheader("KPIs by hour band")
    st.dataframe(hour_df, use_container_width=True, hide_index=True)

with tab_margin:
    margin = data["hourly_margin"].copy()
    if hour_band != "All":
        margin = margin[
            (margin["hour_ist"].between(0, 3) if hour_band == "Night" else ~margin["hour_ist"].between(0, 3))
        ]

    zero_toggle = st.toggle("Include zero-order store-nights in fixed cost", value=True)
    fixed_total = float(margin["fixed_night_store_cost"].sum())
    if not zero_toggle:
        fixed_total = 0.0
        margin["fixed_night_store_cost"] = 0.0
        margin["contribution_margin"] = (
            margin["net_revenue"]
            - margin["rider_cost"]
            - margin["packaging_cost"]
        )

    st.metric("Fixed night-store cost shown", f"INR {fixed_total:,.2f}")
    st.bar_chart(
        margin.set_index("hour_ist")[
            ["net_revenue", "rider_cost", "packaging_cost", "fixed_night_store_cost", "contribution_margin"]
        ],
        use_container_width=True,
    )
    st.dataframe(margin, use_container_width=True, hide_index=True)

with tab_experiment:
    novelty = data["m4_novelty"].copy()
    if experiment_group != "All":
        novelty = novelty.loc[novelty["experiment_group"] == experiment_group]

    st.subheader("Weekly A/B novelty")
    chart_df = novelty.pivot(
        index="week",
        columns="experiment_group",
        values="night_orders_per_assigned_user",
    )
    st.line_chart(chart_df, use_container_width=True)
    st.dataframe(novelty, use_container_width=True, hide_index=True)

    st.subheader("Experiment CIs and p-values")
    st.dataframe(data["m4_summary"], use_container_width=True, hide_index=True)

with tab_forecast:
    forecast = data["forecast"].copy()
    weekly = forecast.loc[forecast["frequency"].eq("weekly")].copy()
    daily = forecast.loc[forecast["frequency"].eq("daily")].copy()
    st.subheader("4-week night demand forecast")
    if not daily.empty:
        chart = daily.set_index("forecast_date")[["predicted_night_orders", "pi95_low", "pi95_high"]]
        st.line_chart(chart, use_container_width=True)
    st.dataframe(daily, use_container_width=True, hide_index=True)
    st.subheader("Weekly forecast")
    st.dataframe(weekly, use_container_width=True, hide_index=True)

    st.subheader("Daytime halo")
    st.dataframe(data["halo"], use_container_width=True, hide_index=True)

with tab_drilldown:
    stores = data["store_city"].copy()
    if city != "All":
        stores = stores.loc[stores["city"] == city]
    st.subheader("Store/city drill-down")
    st.dataframe(stores, use_container_width=True, hide_index=True)
    st.subheader("M1 before/after")
    st.dataframe(data["m1_counts"], use_container_width=True, hide_index=True)

with tab_chat:
    st.subheader("Ask the data")
    st.caption(
        "Answers use only precomputed dashboard tables and JSON. "
        "No API key is required."
    )
    question = st.text_input("Question")

    def answer_question(query: str) -> str:
        q = query.casefold()
        if not q.strip():
            return "Enter a metric question."
        if "q10" in q or "duplicate" in q:
            row = data["m1_counts"].loc[
                data["m1_counts"]["step"].astype(str).str.contains("deduplicate_equivalent", case=False, na=False)
            ]
            if not row.empty:
                return f"Q10: {int(row.iloc[0]['rows_removed'])} duplicate delivered order rows were removed."
        if "q11" in q or "utc" in q:
            audit = json.loads((ROOT / "outputs" / "m1_audit_report.json").read_text(encoding="utf-8"))
            return f"Q11: {audit['verification']['q11_raw_utc_rows']} raw UTC-stamped rows."
        if "q12" in q or "lift" in q:
            exp = data["kpi_experiment_group"]
            free = exp.loc[exp["experiment_group"] == "free_delivery"].iloc[0]
            control = exp.loc[exp["experiment_group"] == "control"].iloc[0]
            lift = (free["night_orders_per_assigned_user"] / control["night_orders_per_assigned_user"] - 1) * 100
            return (
                f"Q12: free delivery = {free['night_orders_per_assigned_user']:.6f} night orders per assigned user; "
                f"control = {control['night_orders_per_assigned_user']:.6f}; lift = {lift:.2f}%."
            )
        if "delivered" in q and ("how many" in q or "q1" in q):
            return f"Q1: {kpis['delivered_orders']} delivered orders after cleaning."
        if "night share" in q or "share" in q:
            night_count = kpis["since_launch_night_orders"]
            total = kpis["since_launch_delivered_orders"]
            return f"The since-launch night share is {night_count / total * 100:.2f}%."
        if "forecast" in q:
            weekly = data["forecast"].loc[data["forecast"]["frequency"].eq("weekly")]
            first = weekly.iloc[0]
            return (
                f"The first forecast week ({first['week_start_ist']}) predicts "
                f"{first['predicted_night_orders']:,.2f} night orders "
                f"(95% prediction interval {first['pi95_low']:,.2f}–{first['pi95_high']:,.2f})."
            )
        if "halo" in q:
            halo = data["halo"]
            pre_free = halo.loc[(halo["period"] == "pre") & (halo["experiment_group"] == "free_delivery"), "daytime_orders_per_assigned_user"].iloc[0]
            post_free = halo.loc[(halo["period"] == "post") & (halo["experiment_group"] == "free_delivery"), "daytime_orders_per_assigned_user"].iloc[0]
            pre_control = halo.loc[(halo["period"] == "pre") & (halo["experiment_group"] == "control"), "daytime_orders_per_assigned_user"].iloc[0]
            post_control = halo.loc[(halo["period"] == "post") & (halo["experiment_group"] == "control"), "daytime_orders_per_assigned_user"].iloc[0]
            did = (post_free - pre_free) - (post_control - pre_control)
            return f"Bonus #1 daytime halo DID = {did:.6f} delivered daytime orders per assigned user."
        if "night enabled" in q or "store-nights" in q:
            return f"There are {kpis['night_enabled_stores']} night-enabled stores."
        if "city" in q and ("net gmv" in q or "gmv" in q):
            city_data = data["kpi_city"].sort_values("net_gmv", ascending=False)
            text = "; ".join(
                f"{row.city}: INR {row.net_gmv:,.2f}"
                for row in city_data.itertuples(index=False)
            )
            return f"Since-launch net GMV by city (refund-adjusted, ranked): {text}."
        return (
            "I cannot answer that from the precomputed tables. "
            "Try: delivered orders, night share, Q10/Q11, Q12/lift, forecast, halo, "
            "night-enabled stores, or net GMV by city."
        )

    if st.button("Answer") or question:
        st.success(answer_question(question))
