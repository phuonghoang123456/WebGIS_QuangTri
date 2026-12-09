
import argparse
import csv
import json
import time

from pathlib import Path

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.data_completeness_service import (
    evaluate_month,
    summarize_results,
)


ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = ROOT / "data" / "quality"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

MAX_RETRIES = 3
RETRY_DELAY = 5

CSV_FIELDS = [
    "year",
    "month",
    "period",
    "start_date",
    "end_date_exclusive",
    "status",
    "quality_level",
    "ndvi_image_count",
    "lst_image_count",
    "scale_m",
    "total_area_km2",
    "valid_area_km2",
    "missing_area_km2",
    "coverage_percent",
    "paired_pixel_count",
    "ndvi_mean",
    "ndvi_min",
    "ndvi_max",
    "lst_mean",
    "lst_min",
    "lst_max",
    "quality_warning",
    "error",
]


def load_existing_results(path):
    if not path.exists():
        return {}

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        records = json.load(file)

    return {
        row["period"]: row
        for row in records
    }


def write_json(path, data):
    temp_path = path.with_suffix(
        path.suffix + ".tmp"
    )

    with temp_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=4,
            allow_nan=False,
        )

    temp_path.replace(path)


def save_results(
    records,
    json_path,
    csv_path,
):
    rows = sorted(
        records.values(),
        key=lambda row: row["period"],
    )

    write_json(
        json_path,
        rows,
    )

    temp_path = csv_path.with_suffix(
        ".csv.tmp"
    )

    with temp_path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=CSV_FIELDS,
            extrasaction="ignore",
        )

        writer.writeheader()
        writer.writerows(rows)

    temp_path.replace(csv_path)


def evaluate_with_retry(year, month):
    last_error = None

    for attempt in range(
        1,
        MAX_RETRIES + 1,
    ):
        try:
            return evaluate_month(
                year,
                month,
            )

        except Exception as error:
            last_error = str(error)

            print(
                f"ATTEMPT {attempt}/{MAX_RETRIES}: "
                f"{last_error}",
                flush=True,
            )

            if attempt < MAX_RETRIES:
                time.sleep(
                    RETRY_DELAY * attempt
                )

    return {
        "year": year,
        "month": month,
        "period": f"{year}-{month:02d}",
        "status": "ERROR",
        "quality_level": "UNKNOWN",
        "coverage_percent": None,
        "error": last_error,
    }


def parse_arguments():
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate MODIS NDVI-LST "
            "data completeness"
        )
    )

    parser.add_argument(
        "--start-year",
        type=int,
        default=2010,
    )

    parser.add_argument(
        "--end-year",
        type=int,
        default=2025,
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Recalculate existing months",
    )

    return parser.parse_args()


def main():
    args = parse_arguments()

    if not (
        2010
        <= args.start_year
        <= args.end_year
        <= 2025
    ):
        raise ValueError(
            "Invalid year range"
        )

    suffix = (
        f"{args.start_year}_{args.end_year}"
    )

    json_path = OUTPUT_DIR / (
        f"data_completeness_{suffix}.json"
    )

    csv_path = OUTPUT_DIR / (
        f"data_completeness_{suffix}.csv"
    )

    summary_path = OUTPUT_DIR / (
        f"data_completeness_summary_{suffix}.json"
    )

    periods = [
        (year, month)
        for year in range(
            args.start_year,
            args.end_year + 1,
        )
        for month in range(1, 13)
    ]

    expected_months = len(periods)

    print("=" * 70)
    print("WEBGIS QUANG TRI")
    print("LONG-TERM DATA COMPLETENESS")
    print("=" * 70)

    initialize_gee()

    print("GEE_CONNECTION: OK")
    print("TOTAL_MONTHS:", expected_months)

    records = load_existing_results(
        json_path
    )

    print(
        "EXISTING_RECORDS:",
        len(records),
    )

    try:
        for index, (year, month) in enumerate(
            periods,
            start=1,
        ):
            period = f"{year}-{month:02d}"

            existing = records.get(period)

            if (
                not args.force
                and existing
                and existing.get("status")
                in (
                    "SUCCESS",
                    "LOW_COVERAGE",
                    "NO_VALID_PIXELS",
                )
            ):
                print(
                    f"[{index}/{expected_months}] "
                    f"{period}: SKIPPED"
                )

                continue

            print("\n" + "-" * 70)

            print(
                f"[{index}/{expected_months}] "
                f"PROCESSING: {period}",
                flush=True,
            )

            started = time.time()

            result = evaluate_with_retry(
                year,
                month,
            )

            records[period] = result

            save_results(
                records,
                json_path,
                csv_path,
            )

            summary = summarize_results(
                list(records.values()),
                expected_months,
            )

            write_json(
                summary_path,
                summary,
            )

            print(
                "STATUS:",
                result.get("status"),
            )

            print(
                "QUALITY:",
                result.get("quality_level"),
            )

            coverage = result.get(
                "coverage_percent"
            )

            print(
                "COVERAGE:",
                (
                    f"{coverage:.2f}%"
                    if coverage is not None
                    else "N/A"
                ),
            )

            print(
                "PAIRED_PIXELS:",
                result.get(
                    "paired_pixel_count"
                ),
            )

            print(
                "ELAPSED:",
                f"{time.time() - started:.2f}s",
            )

            print("PROGRESS_SAVED: OK")

            time.sleep(1)

    except KeyboardInterrupt:
        print(
            "\nSTOPPED BY USER"
        )

        print(
            "Saved results can be resumed."
        )

    finally:
        save_results(
            records,
            json_path,
            csv_path,
        )

        summary = summarize_results(
            list(records.values()),
            expected_months,
        )

        write_json(
            summary_path,
            summary,
        )

        print("\n" + "=" * 70)

        print("FINAL SUMMARY")

        print(
            json.dumps(
                summary,
                indent=4,
                ensure_ascii=False,
            )
        )

        print("\nJSON_FILE:", json_path)
        print("CSV_FILE:", csv_path)
        print("SUMMARY_FILE:", summary_path)

        if (
            summary["evaluated_months"]
            == expected_months
        ):
            print(
                "DATA_COMPLETENESS_SCAN: SUCCESS"
            )

        else:
            print(
                "DATA_COMPLETENESS_SCAN: INCOMPLETE"
            )


if __name__ == "__main__":
    main()
