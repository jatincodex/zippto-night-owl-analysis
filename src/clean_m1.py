#!/usr/bin/env python3
"""Reproducible M1 audit and cleaning pipeline for the Zippto source data."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CLEAN_DIR = DATA_DIR / "cleaned"
OUTPUT_DIR = ROOT / "outputs"
LAUNCH_IST = datetime(2026, 9, 28, tzinfo=timezone(timedelta(hours=5, minutes=30)))
IST = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")
UTC = timezone.utc
CANONICAL_CITIES = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
CITY_ALIASES = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}
INPUT_CSVS = (
    "orders.csv",
    "stores.csv",
    "customers.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_rider_by_hour.csv",
)
DERIVED_FIELDS = (
    "city_raw",
    "created_at_ist",
    "order_hour_ist",
    "is_night_ist",
    "since_launch",
)


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None:
            raise ValueError(f"{path.name} has no CSV header")
        return reader.fieldnames, list(reader)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_timestamp(raw_value: str, source_system: str) -> tuple[datetime, bool]:
    value = raw_value.strip()
    if source_system not in {"app", "legacy_pos"}:
        raise ValueError(f"Unknown source_system timezone policy: {source_system!r}")
    explicit_utc_stamp = value.endswith("Z") or value.endswith("+00:00")
    parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC if source_system == "legacy_pos" else IST)
    if parsed.utcoffset() == timedelta(0):
        explicit_utc_stamp = True
    return parsed.astimezone(IST), explicit_utc_stamp


def canonical_city(value: str) -> str:
    normalized = CITY_ALIASES.get(value.strip().casefold())
    if normalized not in CANONICAL_CITIES:
        raise ValueError(f"Unmapped city spelling: {value!r}")
    return normalized


def is_true(value: str) -> bool:
    normalized = value.strip().casefold()
    if normalized not in {"true", "false"}:
        raise ValueError(f"Expected True/False is_test value, got {value!r}")
    return normalized == "true"


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)


def record_step(
    steps: list[dict[str, Any]],
    step: str,
    before: int,
    after: int,
    note: str,
    rows_removed: int | None = None,
) -> None:
    steps.append(
        {
            "step": step,
            "rows_before": before,
            "rows_after": after,
            "rows_removed": max(before - after, 0) if rows_removed is None else rows_removed,
            "note": note,
        }
    )


def main() -> int:
    orders_path = ROOT / "orders.csv"
    order_fields, raw_orders = read_csv(orders_path)
    if not raw_orders:
        raise ValueError("orders.csv contains no data rows")
    if any(field in order_fields for field in DERIVED_FIELDS):
        raise ValueError("orders.csv unexpectedly contains a derived output column")

    dimension_rows: dict[str, list[dict[str, str]]] = {}
    input_counts: dict[str, int] = {"orders.csv": len(raw_orders)}
    for name in INPUT_CSVS[1:]:
        _, rows = read_csv(ROOT / name)
        dimension_rows[name] = rows
        input_counts[name] = len(rows)
    with (ROOT / "cost_sheet.json").open("r", encoding="utf-8-sig") as source:
        cost_sheet = json.load(source)
    if not isinstance(cost_sheet, dict):
        raise ValueError("cost_sheet.json must contain a JSON object")

    input_hashes = {
        name: file_sha256(ROOT / name)
        for name in (*INPUT_CSVS, "cost_sheet.json")
    }

    steps: list[dict[str, Any]] = []
    raw_count = len(raw_orders)
    record_step(steps, "load_raw_orders", 0, raw_count, "Read orders.csv without modifying it.")

    timestamp_modes: Counter[str] = Counter()
    utc_stamp_count = 0
    utc_z_suffix_count = 0
    utc_plus_suffix_count = 0
    utc_source_count = 0
    utc_source_mismatch_count = 0
    utc_source_mismatch_ids: list[str] = []
    enriched_all: list[dict[str, str]] = []
    timestamp_counts_before = len(raw_orders)
    for row in raw_orders:
        created_at_ist, explicit_utc = parse_timestamp(row["created_at"], row["source_system"])
        legacy_source = row["source_system"] == "legacy_pos"
        if explicit_utc:
            timestamp_modes["explicit_utc"] += 1
        elif row["source_system"] == "legacy_pos":
            timestamp_modes["naive_assumed_utc"] += 1
        else:
            timestamp_modes["naive_assumed_ist"] += 1
        utc_stamp_count += int(explicit_utc)
        utc_z_suffix_count += int(row["created_at"].endswith("Z"))
        utc_plus_suffix_count += int(row["created_at"].endswith("+00:00"))
        utc_source_count += int(legacy_source)
        if explicit_utc != legacy_source:
            utc_source_mismatch_count += 1
            utc_source_mismatch_ids.append(row["order_id"])
        enriched_row = dict(row)
        enriched_row["city_raw"] = row["city"]
        enriched_row["city"] = canonical_city(row["city"])
        enriched_row["created_at_ist"] = created_at_ist.isoformat()
        enriched_row["order_hour_ist"] = str(created_at_ist.hour)
        enriched_row["is_night_ist"] = str(int(0 <= created_at_ist.hour < 4))
        enriched_row["since_launch"] = str(int(created_at_ist >= LAUNCH_IST))
        enriched_all.append(enriched_row)
    record_step(
        steps,
        "normalize_timestamps_and_derive_ist_fields",
        timestamp_counts_before,
        len(enriched_all),
        "UTC-aware values convert to IST; naive app values are assumed IST and naive legacy_pos values UTC.",
    )
    record_step(
        steps,
        "standardize_city_spellings",
        raw_count,
        len(enriched_all),
        "Preserve the source spelling in city_raw and write canonical city values.",
    )

    stores = dimension_rows["stores.csv"]
    customers = dimension_rows["customers.csv"]
    riders = dimension_rows["riders.csv"]
    store_by_id = {row["store_id"]: row for row in stores}
    customer_ids = {row["customer_id"] for row in customers}
    rider_ids = {row["rider_id"] for row in riders}
    if len(store_by_id) != len(stores):
        raise ValueError("stores.csv contains duplicate store_id values")
    delivered_ids_raw: set[str] = {
        row["order_id"] for row in raw_orders if row["status"] == "DELIVERED"
    }
    refund_ids_raw: set[str] = {
        row["order_id"] for row in raw_orders if row["status"] == "REFUNDED"
    }
    refund_delivered_overlap = sorted(delivered_ids_raw & refund_ids_raw)
    exact_row_counter = Counter(tuple(row[field] for field in order_fields) for row in raw_orders)
    raw_full_duplicate_excess = sum(count - 1 for count in exact_row_counter.values() if count > 1)
    raw_full_duplicate_groups = sum(count > 1 for count in exact_row_counter.values())
    raw_id_counts = Counter(row["order_id"] for row in raw_orders)
    duplicate_id_groups = sum(count > 1 for count in raw_id_counts.values())
    duplicate_id_excess = sum(count - 1 for count in raw_id_counts.values() if count > 1)
    record_step(
        steps,
        "audit_duplicates_and_refund_order_id_overlap",
        raw_count,
        raw_count,
        "Audit exact full-row duplicates, duplicate order_ids, and REFUNDED/DELIVERED ID overlap before deduplication.",
    )

    city_store_mismatches = [
        {
            "order_id": row["order_id"],
            "store_id": row["store_id"],
            "order_city": row["city"],
            "store_city": store_by_id[row["store_id"]]["city"],
        }
        for row in enriched_all
        if row["store_id"] in store_by_id and row["city"] != store_by_id[row["store_id"]]["city"]
    ]
    city_store_missing_store_ids = sorted(
        {row["store_id"] for row in enriched_all if row["store_id"] not in store_by_id}
    )

    not_test = [row for row in enriched_all if not is_true(row["is_test"])]
    record_step(
        steps,
        "exclude_test_orders",
        raw_count,
        len(not_test),
        "Exclude rows whose is_test value is True; raw rows remain unchanged.",
    )

    delivered_pre_dedup = [row for row in not_test if row["status"] == "DELIVERED"]
    refunds = [row for row in not_test if row["status"] == "REFUNDED"]
    cancelled_count = sum(row["status"] == "CANCELLED" for row in not_test)
    other_status_rows = [
        row for row in not_test if row["status"] not in {"DELIVERED", "REFUNDED", "CANCELLED"}
    ]
    record_step(
        steps,
        "select_delivered_order_base",
        len(not_test),
        len(delivered_pre_dedup),
        f"Keep DELIVERED rows for the order base; retain {len(refunds)} REFUNDED rows separately and exclude {cancelled_count} CANCELLED rows.",
    )
    record_step(
        steps,
        "extract_refund_rows",
        len(not_test),
        len(refunds),
        "Separate REFUNDED rows by their original order_id; this branch preserves rows and does not remove them from the delivered-base count.",
        rows_removed=0,
    )

    delivered_groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in delivered_pre_dedup:
        delivered_groups[row["order_id"]].append(row)
    cleaned_delivered: list[dict[str, str]] = []
    duplicate_delivered_rows_removed = 0
    deduplicated_order_id_groups = 0
    conflicting_delivered_order_ids: list[dict[str, Any]] = []
    keep_by_order_id: dict[str, bool] = {}
    for order_id, group in delivered_groups.items():
        signatures = {
            tuple(
                row["created_at_ist"]
                if field == "created_at"
                else row["city"]
                if field == "city"
                else row[field]
                for field in order_fields
                if field != "source_system"
            )
            for row in group
        }
        keep_by_order_id[order_id] = len(signatures) > 1
        if len(signatures) == 1 and len(group) > 1:
            duplicate_delivered_rows_removed += len(group) - 1
            deduplicated_order_id_groups += 1
        elif len(signatures) > 1:
            conflicting_delivered_order_ids.append(
                {
                    "order_id": order_id,
                    "row_count": len(group),
                    "distinct_normalized_payloads": len(signatures),
                }
            )
    kept_order_ids: set[str] = set()
    for row in delivered_pre_dedup:
        order_id = row["order_id"]
        if keep_by_order_id[order_id]:
            cleaned_delivered.append(row)
        elif order_id not in kept_order_ids:
            cleaned_delivered.append(row)
            kept_order_ids.add(order_id)
    record_step(
        steps,
        "deduplicate_equivalent_delivered_order_ids",
        len(delivered_pre_dedup),
        len(cleaned_delivered),
        "Deduplicate non-test DELIVERED rows by order_id only when canonical city, normalized timestamp, and all other transaction fields agree; preserve conflicting IDs.",
    )

    cleaned_delivered_ids = {row["order_id"] for row in cleaned_delivered}
    for refund in refunds:
        refund["matches_delivered_order_id"] = str(
            int(refund["order_id"] in cleaned_delivered_ids)
        )
    fk_missing = {
        "customer_id": sum(row["customer_id"] not in customer_ids for row in cleaned_delivered),
        "store_id": sum(row["store_id"] not in store_by_id for row in cleaned_delivered),
        "rider_id": sum(row["rider_id"] not in rider_ids for row in cleaned_delivered),
    }
    fk_missing_order_ids = {
        "customer_id": sorted(
            {row["order_id"] for row in cleaned_delivered if row["customer_id"] not in customer_ids}
        ),
        "store_id": sorted(
            {row["order_id"] for row in cleaned_delivered if row["store_id"] not in store_by_id}
        ),
        "rider_id": sorted(
            {row["order_id"] for row in cleaned_delivered if row["rider_id"] not in rider_ids}
        ),
    }
    record_step(
        steps,
        "validate_delivered_foreign_keys",
        len(cleaned_delivered),
        len(cleaned_delivered),
        "Check customer_id, store_id, and rider_id against their dimension inputs without dropping rows.",
    )

    delivered_week_counts: Counter[str] = Counter()
    for row in cleaned_delivered:
        created_at_ist = datetime.fromisoformat(row["created_at_ist"])
        week_start = created_at_ist.date() - timedelta(days=created_at_ist.weekday())
        delivered_week_counts[week_start.isoformat()] += 1
    raw_status_counts = Counter(row["status"] for row in raw_orders)
    eligible_status_counts = Counter(row["status"] for row in not_test)
    raw_city_spellings = Counter(row["city_raw"] for row in enriched_all)
    cleaned_order_id_counts = Counter(row["order_id"] for row in cleaned_delivered)
    remaining_duplicate_order_ids = sum(count > 1 for count in cleaned_order_id_counts.values())
    remaining_duplicate_order_id_excess = sum(
        count - 1 for count in cleaned_order_id_counts.values() if count > 1
    )
    eligible_delivered_exact_keys = Counter(
        tuple(row["city_raw"] if field == "city" else row[field] for field in order_fields)
        for row in delivered_pre_dedup
    )
    eligible_delivered_exact_duplicate_excess = sum(
        count - 1 for count in eligible_delivered_exact_keys.values() if count > 1
    )

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_fields = [*order_fields, *DERIVED_FIELDS]
    write_csv(CLEAN_DIR / "orders_delivered.csv", output_fields, cleaned_delivered)
    write_csv(
        CLEAN_DIR / "refunds.csv",
        [*output_fields, "matches_delivered_order_id"],
        refunds,
    )
    audit_report: dict[str, Any] = {
        "pipeline": "M1 Data Quality & Audit",
        "inputs": {
            "row_counts": input_counts,
            "cost_sheet.json": {
                "top_level_keys": sorted(cost_sheet.keys()),
                "key_count": len(cost_sheet),
            },
            "sha256": input_hashes,
        },
        "raw_orders": {
            "row_count": raw_count,
            "status_counts": dict(sorted(raw_status_counts.items())),
            "test_rows": sum(is_true(row["is_test"]) for row in raw_orders),
            "city_spellings": dict(sorted(raw_city_spellings.items())),
        },
        "timestamps": {
            "q11_raw_utc_rows": utc_stamp_count,
            "explicit_utc_timestamp_rows": utc_stamp_count,
            "z_suffix_rows": utc_z_suffix_count,
            "plus_00_00_suffix_rows": utc_plus_suffix_count,
            "legacy_pos_source_rows": utc_source_count,
            "timestamp_source_mismatch_rows": utc_source_mismatch_count,
            "mismatch_order_ids": sorted(utc_source_mismatch_ids),
            "interpretation_counts": dict(sorted(timestamp_modes.items())),
            "naive_timestamp_policy": {
                "app": "Assumed Asia/Kolkata local time.",
                "legacy_pos": "Assumed UTC.",
            },
        },
        "duplicates": {
            "raw_exact_full_row_duplicate_groups": raw_full_duplicate_groups,
            "raw_exact_full_row_duplicate_excess_rows": raw_full_duplicate_excess,
            "raw_duplicate_order_id_groups": duplicate_id_groups,
            "raw_duplicate_order_id_excess_rows": duplicate_id_excess,
            "delivered_non_test_exact_full_row_duplicate_excess_rows": eligible_delivered_exact_duplicate_excess,
            "q10_duplicate_delivered_rows_removed": duplicate_delivered_rows_removed,
            "q10_delivered_order_id_groups_deduplicated": deduplicated_order_id_groups,
            "conflicting_delivered_order_id_groups_preserved": len(conflicting_delivered_order_ids),
            "conflicting_delivered_order_ids": conflicting_delivered_order_ids,
            "cleaned_delivered_duplicate_order_id_groups": remaining_duplicate_order_ids,
            "cleaned_delivered_duplicate_order_id_excess_rows": remaining_duplicate_order_id_excess,
            "refund_delivered_shared_order_id_count_before_deduplication": len(refund_delivered_overlap),
            "refund_delivered_shared_order_ids_before_deduplication": refund_delivered_overlap,
        },
        "city_audit": {
            "canonical_cities": sorted(CANONICAL_CITIES),
            "distinct_raw_spellings": len(raw_city_spellings),
            "order_store_city_mismatch_rows": len(city_store_mismatches),
            "order_store_city_mismatches": city_store_mismatches,
            "missing_store_id_values": city_store_missing_store_ids,
        },
        "cleaning": {
            "non_test_rows": len(not_test),
            "delivered_rows_before_exact_deduplication": len(delivered_pre_dedup),
            "cleaned_delivered_order_rows": len(cleaned_delivered),
            "refund_rows_kept_separate": len(refunds),
            "refund_rows_matching_cleaned_delivered_order_id": sum(
                refund["matches_delivered_order_id"] == "1" for refund in refunds
            ),
            "refund_rows_not_matching_cleaned_delivered_order_id": sum(
                refund["matches_delivered_order_id"] == "0" for refund in refunds
            ),
            "cancelled_rows_excluded_from_order_base": cancelled_count,
            "other_status_rows_excluded_from_order_base": len(other_status_rows),
            "foreign_key_missing_rows_in_cleaned_delivered": fk_missing,
            "foreign_key_missing_order_ids_in_cleaned_delivered": fk_missing_order_ids,
        },
        "verification": {
            "q10_duplicate_order_rows_removed": duplicate_delivered_rows_removed,
            "q11_raw_utc_rows": utc_stamp_count,
            "delivered_rows_across_weeks": dict(sorted(delivered_week_counts.items())),
            "delivered_week_count": len(delivered_week_counts),
            "expected_week_count": 16,
            "all_16_weeks_present": len(delivered_week_counts) == 16,
            "delivered_weekly_total_matches_cleaned_base": sum(delivered_week_counts.values())
            == len(cleaned_delivered),
        },
        "steps": steps,
        "outputs": [
            "data/cleaned/orders_delivered.csv",
            "data/cleaned/refunds.csv",
            "outputs/m1_before_after.csv",
            "outputs/ai_judgment_m1_notes.md",
        ],
    }
    report_path = OUTPUT_DIR / "m1_audit_report.json"
    report_path.write_text(
        json.dumps(audit_report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    with (OUTPUT_DIR / "m1_before_after.csv").open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=["step", "rows_before", "rows_after", "rows_removed", "note"],
        )
        writer.writeheader()
        writer.writerows(steps)

    print(f"Q10 duplicate delivered order rows removed: {duplicate_delivered_rows_removed}")
    print(f"Q11 raw UTC-stamped rows: {utc_stamp_count}")
    print(
        "DELIVERED sanity: "
        f"{len(cleaned_delivered)} cleaned rows over {len(delivered_week_counts)} weeks "
        f"(expected 16 weeks)"
    )
    print(f"Refund rows retained separately: {len(refunds)}")
    print(f"Audit report: {report_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, csv.Error, json.JSONDecodeError) as error:
        print(f"M1 pipeline failed: {error}", file=sys.stderr)
        raise SystemExit(1)
