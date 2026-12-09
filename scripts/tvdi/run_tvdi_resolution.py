
import argparse
import json
import math

from pathlib import Path

import pandas as pd

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.tvdi_resolution_service import (
    evaluate_monthly_resolution,
)


ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    ROOT / "data" / "tvdi" / "resolution"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


PERIODS = [
    (2010, 2),
    (2010, 6),
    (2010, 7),
    (2025, 6),
]


def format_value(value):
    if value is None:
        return "N/A"

    if isinstance(value, (int, float)):
        return f"{value:.4f}"

    return str(value)


def validate_result(result):
    assert len(result["results"]) == 4

    expected_ids = {
        "S01", "S02", "S03", "S04"
    }

    actual_ids = {
        row["config_id"]
        for row in result["results"]
    }

    assert actual_ids == expected_ids

    for row in result["results"]:

        assert 0 <= row["sample_count"] <= 4500

        assert (
            0 <= row["joint_coverage_percent"]
            <= 100.000001
        )

        if row["requested_scale_m"] is not None:

            assert math.isclose(
                row["actual_scale_m"],
                row["requested_scale_m"],
                rel_tol=0.001,
            )

        spatial = row.get(
            "spatial_statistics"
        )

        if not spatial:
            continue

        if spatial["valid_area_km2"] <= 0:
            continue

        assert (
            0 <= spatial["min"]
            <= spatial["mean"]
            <= spatial["max"]
            <= 1
        )

        class_area = sum(
            item["area_km2"]
            for item in spatial["classes"]
        )

        assert math.isclose(
            class_area,
            spatial["valid_area_km2"],
            rel_tol=1e-5,
            abs_tol=0.01,
        )


def evaluate_period(year, month):
    period = f"{year}_{month:02d}"

    print("\n" + "=" * 80)

    print("PERIOD:", period)

    result = evaluate_monthly_resolution(
        year,
        month,
    )

    validate_result(result)

    rows = []

    for row in result["results"]:

        print(
            "\nCONFIG:", row["config_id"]
        )

        print(
            "SCALE_M:",
            row["actual_scale_m"],
        )

        print(
            "STATUS:",
            row["status"],
        )

        print(
            "SAMPLE_COUNT:",
            row["sample_count"],
        )

        print(
            "VALID_BINS:",
            row["valid_bin_count"],
        )

        print(
            "JOINT_COVERAGE:",
            format_value(
                row["joint_coverage_percent"]
            ),
        )

        print(
            "DRY_R2:",
            format_value(row["dry_r2"]),
        )

        print(
            "WET_R2:",
            format_value(row["wet_r2"]),
        )

        print(
            "TVDI_MEAN:",
            format_value(row["tvdi_mean"]),
        )

        print(
            "TVDI_COVERAGE:",
            format_value(
                row["tvdi_coverage_percent"]
            ),
        )

        print(
            "SEVERE_AREA_KM2:",
            format_value(
                row["severe_drought_area_km2"]
            ),
        )

        print(
            "WARNINGS:",
            row["warnings"],
        )

        flat = {
            key: value

            for key, value in row.items()

            if key not in (
                "regression",
                "spatial_statistics",
                "warnings",
            )
        }

        flat["warnings"] = " | ".join(
            row["warnings"]
        )

        rows.append(flat)

    json_file = OUTPUT_DIR / (
        f"tvdi_resolution_{period}.json"
    )

    with json_file.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=4,
            allow_nan=False,
        )

    csv_file = OUTPUT_DIR / (
        f"tvdi_resolution_{period}.csv"
    )

    pd.DataFrame(rows).to_csv(
        csv_file,
        index=False,
        encoding="utf-8-sig",
    )

    print("RESULT_FILE:", json_file)

    return rows


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--year",
        type=int,
    )

    parser.add_argument(
        "--month",
        type=int,
    )

    args = parser.parse_args()

    if (
        (args.year is None)
        != (args.month is None)
    ):
        parser.error(
            "Provide both --year and --month"
        )

    if args.year is not None:

        if not 2010 <= args.year <= 2025:
            parser.error("Invalid year")

        if not 1 <= args.month <= 12:
            parser.error("Invalid month")

        periods = [
            (args.year, args.month)
        ]

    else:
        periods = PERIODS

    print("=" * 80)
    print("WEBGIS QUANG TRI")
    print("TVDI RESOLUTION SENSITIVITY")
    print("=" * 80)

    initialize_gee()

    print("GEE_CONNECTION: OK")

    passed = 0

    failed = 0

    all_rows = []

    for year, month in periods:

        try:
            rows = evaluate_period(
                year,
                month,
            )

            all_rows.extend(rows)

            passed += 1

            print(
                "PERIOD_RESULT: SUCCESS"
            )

        except Exception as error:

            failed += 1

            print(
                "PERIOD_RESULT: FAILED"
            )

            print(
                "ERROR:",
                repr(error),
            )

    if all_rows:

        if args.year is not None:

            filename = (
                f"tvdi_resolution_pilot_"
                f"{args.year}_{args.month:02d}.csv"
            )

        else:

            filename = (
                "tvdi_resolution_all.csv"
            )

        output_file = OUTPUT_DIR / filename

        pd.DataFrame(all_rows).to_csv(
            output_file,
            index=False,
            encoding="utf-8-sig",
        )

        print("COMBINED_FILE:", output_file)

    print("\n" + "=" * 80)

    print("TOTAL_PERIODS:", len(periods))

    print("PASSED_PERIODS:", passed)

    print("FAILED_PERIODS:", failed)

    print(
        "TOTAL_CONFIGURATIONS:",
        len(all_rows),
    )

    if (
        failed == 0
        and len(all_rows) == len(periods) * 4
    ):

        print("ALL_TASKS: SUCCESS")

    else:

        print("ALL_TASKS: FAILED")

        raise SystemExit(1)


if __name__ == "__main__":
    main()
