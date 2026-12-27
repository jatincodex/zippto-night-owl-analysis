#!/usr/bin/env python3
"""Reconcile and export the consolidated Zippto Day 5 report."""

from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

import markdown
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report"
OUTPUT = ROOT / "outputs"


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


def md_table(frame: pd.DataFrame, columns: list[str] | None = None) -> str:
    selected = frame if columns is None else frame[columns]
    return selected.to_markdown(index=False)


def inline_pdf_text(value: object) -> str:
    import html
    import re

    text = html.escape(str(value))
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`(.+?)`", r'<font name="Courier">\1</font>', text)
    return text


def export_pdf_with_reportlab(md_path: Path, pdf_path: Path) -> None:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        PageBreak,
    )

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Small", parent=styles["Normal"], fontSize=7.2, leading=9.2))
    styles.add(ParagraphStyle(name="Table", parent=styles["Normal"], fontSize=5.8, leading=7.1))
    styles.add(ParagraphStyle(name="TitleSmall", parent=styles["Heading1"], fontSize=18, leading=21))
    styles.add(ParagraphStyle(name="HeadingSmall", parent=styles["Heading2"], fontSize=11, leading=13))

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    story = []
    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            i += 1
            continue
        if line == '<div class="pagebreak"></div>':
            story.append(PageBreak())
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and lines[i + 1].startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].startswith("|"):
                row = [cell.strip() for cell in lines[i].strip().strip("|").split("|")]
                if not all(set(cell) <= {"-", ":"} for cell in row):
                    table_lines.append(row)
                i += 1
            if table_lines:
                col_count = max(len(row) for row in table_lines)
                normalized = [row + [""] * (col_count - len(row)) for row in table_lines]
                table_data = [
                    [Paragraph(inline_pdf_text(cell), styles["Table"]) for cell in row]
                    for row in normalized
                ]
                table = Table(table_data, repeatRows=1, hAlign="LEFT")
                table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#94a3b8")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("LEFTPADDING", (0, 0), (-1, -1), 2),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                            ("TOPPADDING", (0, 0), (-1, -1), 2),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                        ]
                    )
                )
                story.extend([table, Spacer(1, 5)])
            continue
        if line.startswith("# "):
            story.append(Paragraph(inline_pdf_text(line[2:].strip()), styles["TitleSmall"]))
        elif line.startswith("## "):
            story.append(Paragraph(inline_pdf_text(line[3:].strip()), styles["HeadingSmall"]))
        elif line.startswith("### "):
            story.append(Paragraph(inline_pdf_text(line[4:].strip()), styles["Heading3"]))
        elif line.startswith("- "):
            story.append(Paragraph("• " + inline_pdf_text(line[2:].strip()), styles["Small"]))
        else:
            story.append(Paragraph(inline_pdf_text(line), styles["Normal"]))
        i += 1
    doc.build(story)


def verify() -> dict[str, object]:
    audit = json.loads((OUTPUT / "m1_audit_report.json").read_text(encoding="utf-8"))
    m2_hours = read_csv(OUTPUT / "m2_margin_by_hour_city.csv")
    m2_order_margin = read_csv(OUTPUT / "m2_margin_per_order.csv")
    since_launch_margin = m2_order_margin.loc[
        m2_order_margin["since_launch"].astype(bool)
    ]
    m3 = (OUTPUT / "m3_answers_table.md").read_text(encoding="utf-8")
    m4 = read_csv(OUTPUT / "m4_experiment_summary.csv")
    novelty = read_csv(OUTPUT / "m4_weekly_novelty.csv")
    halo = read_csv(OUTPUT / "bonus_halo.csv")
    forecast = read_csv(OUTPUT / "bonus_forecast_4w.csv")
    dashboard = json.loads(
        (OUTPUT / "dashboard_data" / "kpis.json").read_text(encoding="utf-8")
    )

    assert audit["raw_orders"]["row_count"] == 340249
    assert audit["verification"]["q10_duplicate_order_rows_removed"] == 3461
    assert audit["verification"]["q11_raw_utc_rows"] == 102224
    assert audit["verification"]["delivered_week_count"] == 16
    assert dashboard["delivered_orders"] == 316981
    assert dashboard["since_launch_delivered_orders"] == 173726
    assert dashboard["since_launch_night_orders"] == 29343
    assert dashboard["assigned_users"] == 42000
    assert dashboard["post_launch_nights"] == 56

    night_orders = since_launch_margin.loc[
        since_launch_margin["hour_band"] == "Night"
    ]
    night_fixed_cost = float(night_orders["fixed_night_store_cost_allocated"].sum())
    night_cm_per_order = float(night_orders["contribution_margin"].sum()) / len(
        night_orders
    )
    day_orders = since_launch_margin.loc[
        since_launch_margin["hour_band"] == "Day"
    ]
    day_cm_per_order = float(day_orders["contribution_margin"].sum()) / len(day_orders)
    assert abs(night_fixed_cost - 2060800.0) < 0.01
    assert round(night_cm_per_order, 2) == -21.52
    assert round(day_cm_per_order, 2) == 97.17

    freq = m4.loc[m4["metric"] == "Night frequency per assigned user"].iloc[0]
    cm = m4.loc[m4["metric"] == "Variable CM per assigned user"].iloc[0]
    assert abs(float(freq["relative_lift_pct"]) - 14.854998) < 0.000002
    assert abs(float(cm["absolute_lift"]) - (-12.477387)) < 0.000002

    assert novelty["week"].min() == 1
    assert novelty["week"].max() == 8
    assert len(novelty) == 16
    assert len(halo) == 4
    assert (forecast["frequency"] == "daily").sum() == 28
    assert (forecast["frequency"] == "weekly").sum() == 4
    assert m3.count("| Q") >= 12

    return {
        "audit": audit,
        "m2_hours": m2_hours,
        "since_launch_margin": since_launch_margin,
        "m4": m4,
        "novelty": novelty,
        "halo": halo,
        "forecast": forecast,
        "dashboard": dashboard,
    }


def main() -> int:
    REPORT.mkdir(parents=True, exist_ok=True)
    verified = verify()
    audit = verified["audit"]
    m2_hours = verified["m2_hours"]
    m4 = verified["m4"]
    novelty = verified["novelty"]
    halo = verified["halo"]
    forecast = verified["forecast"]
    dashboard = verified["dashboard"]

    ist = timezone(timedelta(hours=5, minutes=30), name="IST")
    generated = datetime.now(tz=ist)
    submission_note = ""
    cutoff = datetime(2026, 12, 26, 23, 59, tzinfo=ist)
    if generated >= cutoff:
        submission_note = (
            f"\n**Submission note:** This report was generated at {generated.isoformat(timespec='minutes')}. "
            "It falls at or after 2026-12-26 23:59 IST and should be treated as a post-cutoff submission revision.\n"
        )

    m1_table = pd.DataFrame(
        [
            ("Raw orders", 340249, "Verified input row count"),
            ("Exact full-row duplicate excess", 1133, "Raw audit"),
            ("Duplicate order-ID excess", 3702, "Raw audit"),
            ("Q10 duplicate delivered rows removed", 3461, "Cleaned delivered base"),
            ("Q11 raw UTC-stamped rows", 102224, "Raw UTC syntax"),
            ("Test orders excluded", 917, "is_test=True"),
            ("Refund rows retained separately", 10128, "Negative status rows"),
            ("Cleaned delivered orders", 316981, "16 weeks"),
        ],
        columns=["Check", "Exact value", "Basis"],
    )

    m4_selected = m4[m4["metric"].isin(
        [
            "Night conversion (>=1 night order)",
            "Night frequency per assigned user",
            "Night AOV per delivered night order",
            "Variable CM per assigned user",
        ]
    )][[
        "metric",
        "control",
        "free_delivery",
        "absolute_lift",
        "ci95_low",
        "ci95_high",
        "p_value",
        "method",
    ]]

    halo_did = (
        halo.loc[(halo["period"] == "post") & (halo["experiment_group"] == "free_delivery"), "daytime_orders_per_assigned_user"].iloc[0]
        - halo.loc[(halo["period"] == "pre") & (halo["experiment_group"] == "free_delivery"), "daytime_orders_per_assigned_user"].iloc[0]
    ) - (
        halo.loc[(halo["period"] == "post") & (halo["experiment_group"] == "control"), "daytime_orders_per_assigned_user"].iloc[0]
        - halo.loc[(halo["period"] == "pre") & (halo["experiment_group"] == "control"), "daytime_orders_per_assigned_user"].iloc[0]
    )

    weekly_forecast = forecast.loc[forecast["frequency"] == "weekly"].copy()
    cfo = (REPORT / "cfo_memo_1page.md").read_text(encoding="utf-8")
    m3_text = (OUTPUT / "m3_answers_table.md").read_text(encoding="utf-8")
    since_launch_margin = verified["since_launch_margin"]
    night_orders = since_launch_margin.loc[
        since_launch_margin["hour_band"] == "Night"
    ]
    night_fixed_cost = float(night_orders["fixed_night_store_cost_allocated"].sum())
    night_cm_per_order = float(night_orders["contribution_margin"].sum()) / len(
        night_orders
    )
    day_orders = since_launch_margin.loc[
        since_launch_margin["hour_band"] == "Day"
    ]
    day_cm_per_order = float(day_orders["contribution_margin"].sum()) / len(day_orders)

    report = [
        cfo,
        "\n<div class=\"pagebreak\"></div>\n",
        submission_note,
        "# Consolidated Public Report\n",
        f"**Report generated:** {generated.isoformat(timespec='minutes')}\n",
        "## M1 — Data Quality & Audit\n",
        md_table(m1_table),
        "\n### Refund and join checks\n",
        "- REFUNDED/DELIVERED shared raw `order_id` count: **0**.",
        "- City/store city mismatches: **0**.",
        "- Cleaned customer/store/rider foreign-key misses: **0 / 0 / 0**.",
        "- Canonical cities: Bengaluru, Mumbai, Gurugram, Hyderabad.",
        "\n## M2 — Unit Economics Waterfall\n",
        md_table(m2_hours),
        f"\nFixed night-store cost: **INR {night_fixed_cost:,.2f}** across 16 night-enabled stores "
        f"and {dashboard['post_launch_nights']} nights. Night contribution margin: "
        f"**INR {night_cm_per_order:.2f} per order**; "
        f"day contribution margin: **INR {day_cm_per_order:.2f} per order**.",
        "\n## M3 — 12 Business Questions\n",
        m3_text,
        "\n## M4 — Experiment Readout\n",
        md_table(m4_selected),
        "\n### Novelty Curve: Weeks 1–8\n",
        md_table(novelty),
        "\n## M5 — Dashboard and Public Reporting\n",
        "- The Streamlit app is implemented in `app.py`; compact verified slices are under `outputs/dashboard_data/`.",
        "- Local verification: Streamlit returned HTTP 200 at `http://127.0.0.1:8501`.",
        "- Public Streamlit URL: https://zippto-night-owl-analysis-5ncy72jafr9ucrb3apppaya.streamlit.app/ (GET returned HTTP 200; browser rendering and incognito interaction were not verified).",
        "- Public Report Doc URL: https://docs.google.com/document/d/1K78kE1vX0nSsfS2nztQjhCwH6rFwbIRgpLwe-hA1eWU/edit?usp=sharing (unauthenticated GET returned HTTP 401; public access is not verified).",
        "- Ask-the-data is deterministic and grounded only in precomputed dashboard slices and the M1 audit JSON.",
        "- Full reconciliation: `outputs/m5_dashboard_check.md`.",
        "\n## Bonus #1 — Daytime Halo\n",
        md_table(halo),
        f"\nDifference-in-difference: **{halo_did:.6f} delivered daytime orders per assigned user**.",
        "\n## Bonus #2 — 4-Week Night-Demand Forecast\n",
        md_table(weekly_forecast),
        "\nForecast values are residual-based least-squares trend/weekday estimates with 95% prediction intervals.",
        "\n## Bonus #3 — Ask the Data\n",
        "- Implemented in the Streamlit dashboard.",
        "- Grounded lookups: delivered orders, night share, Q10, Q11, Q12/lift, forecast, halo, night-enabled stores, and city net GMV.",
        "- Unsupported questions return an explicit fallback rather than invented numbers.",
        "\n## Figure Reconciliation\n",
        "- M1: 316981 cleaned delivered orders; 3461 duplicate rows removed; 102224 UTC rows.",
        f"- M2: fixed cost INR {night_fixed_cost:.2f}; night CM INR {night_cm_per_order:.2f}; day CM INR {day_cm_per_order:.2f}.",
        "- M3: night share 16.89%; on-time 80.31% night / 66.58% day.",
        "- M4: frequency lift 14.85%; conversion 0.3531 percentage-point change; variable-CM difference INR -12.477387.",
    ]
    (REPORT / "zippto_night_owl_report.md").write_text(
        "\n".join(report) + "\n",
        encoding="utf-8",
    )

    md_path = REPORT / "zippto_night_owl_report.md"
    pdf_path = REPORT / "zippto_night_owl_report.pdf"
    try:
        from weasyprint import HTML

        md_text = md_path.read_text(encoding="utf-8")
        html_body = markdown.markdown(
            md_text,
            extensions=["tables", "fenced_code", "sane_lists"],
        )
        css = """
        @page { size: A4; margin: 14mm 16mm; }
        body { font-family: Arial, sans-serif; font-size: 9.5pt; line-height: 1.32; color: #1f2937; }
        h1 { font-size: 20pt; margin-top: 0; }
        h2 { font-size: 14pt; border-bottom: 1px solid #cbd5e1; margin-top: 18pt; }
        h3 { font-size: 11pt; }
        table { border-collapse: collapse; width: 100%; margin: 6pt 0 12pt; font-size: 7.5pt; }
        th, td { border: 1px solid #94a3b8; padding: 3.5pt 4pt; vertical-align: top; }
        th { background: #e2e8f0; }
        code { font-size: 7pt; overflow-wrap: anywhere; }
        .pagebreak { break-after: page; }
        """
        HTML(
            string=f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{html_body}</body></html>",
            base_url=str(REPORT),
        ).write_pdf(pdf_path)
    except (ImportError, OSError, RuntimeError):
        export_pdf_with_reportlab(md_path, pdf_path)

    print(f"Consolidated Markdown: {REPORT / 'zippto_night_owl_report.md'}")
    print(f"Consolidated PDF: {REPORT / 'zippto_night_owl_report.pdf'}")
    print(f"Generated at: {generated.isoformat(timespec='minutes')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
