
import argparse
import json
import time

from pathlib import Path

import pandas as pd

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.modis_timeseries_service import (
    get_yearly_monthly_modis,
)


ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    ROOT
    / "data"
    / "trends"
    / "monthly"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

MAX_RETRIES = 3


def save_json(path, data):

    temporary = path.with_suffix(
        ".json.tmp"
    )

    with temporary.open(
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

    temporary.replace(path)


def validate_records(records, year):

    if len(records) != 12:

        raise ValueError(
            "Expected 12 monthly records"
        )

    months = {
        int(row["month"])
        for row in records
    }

    if months != set(range(1, 13)):

        raise ValueError(
            "Invalid monthly records"
        )

    if any(
        int(row["year"]) != year
        for row in records
    ):

        raise ValueError(
            "Invalid year"
        )

    for row in records:

        ndvi = row.get("ndvi_mean")

        if ndvi is not None:

            if not -1 <= ndvi <= 1:

                raise ValueError(
                    "NDVI outside valid range"
                )

        for key in (
            "ndvi_coverage_percent",
            "lst_coverage_percent",
        ):

            coverage = row.get(key)

            if coverage is not None:

                if not 0 <= coverage <= 100.000001:

                    raise ValueError(
                        "Invalid coverage"
                    )


def load_year(year):

    path = (
        OUTPUT_DIR
        / f"modis_monthly_{year}.json"
    )

    if not path.exists():

        return None

    try:

        with path.open(
            "r",
            encoding="utf-8",
        ) as file:

            records = json.load(file)

        validate_records(
            records, year
        )

        return records

    except (
        ValueError,
        KeyError,
        OSError,
        TypeError,
    ):

        return None


def collect_year(year):

    for attempt in range(
        1,
        MAX_RETRIES + 1,
    ):

        try:

            print(
                f"YEAR: {year} | "
                f"ATTEMPT: {attempt}"
            )

            records = (
                get_yearly_monthly_modis(
                    year
                )
            )

            validate_records(
                records, year
            )

            return records

        except Exception as error:

            print(
                "ERROR:",
                repr(error),
            )

            if attempt == MAX_RETRIES:

                raise

            time.sleep(5 * attempt)


def format_value(value):

    if value is None:

        return "N/A"

    return f"{value:.4f}"


def print_records(records):

    for row in records:

        print(

            row["period"],

            "| NDVI:",
            format_value(
                row["ndvi_mean"]
            ),

            "| NDVI_COVERAGE:",
            format_value(
                row["ndvi_coverage_percent"]
            ),

            "| LST:",
            format_value(
                row["lst_mean"]
            ),

            "| LST_COVERAGE:",
            format_value(
                row["lst_coverage_percent"]
            ),

            "| STATUS:",
            row["status"],
        )


def export_results(
    records,
    start_year,
    end_year,
):

    records.sort(
        key=lambda row: (
            row["year"],
            row["month"],
        )
    )

    name = (
        f"modis_monthly_"
        f"{start_year}_{end_year}"
    )

    json_path = (
        OUTPUT_DIR / f"{name}.json"
    )

    csv_path = (
        OUTPUT_DIR / f"{name}.csv"
    )

    save_json(
        json_path,
        records,
    )

    frame = pd.DataFrame(records)

    frame["warnings"] = (
        frame["warnings"]
        .apply(
            lambda values: " | ".join(values)
        )
    )

    frame.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig",
    )

    print("JSON_FILE:", json_path)

    print("CSV_FILE:", csv_path)


def main():

    parser = argparse.ArgumentParser()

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
    )

    args = parser.parse_args()

    if not (
        2010
        <= args.start_year
        <= args.end_year
        <= 2025
    ):

        parser.error(
            "Invalid year range"
        )

    initialize_gee()

    print("=" * 80)

    print("WEBGIS QUANG TRI")

    print("MODIS TIME SERIES COLLECTION")

    print("=" * 80)

    all_records = []

    failed_years = []

    for year in range(
        args.start_year,
        args.end_year + 1,
    ):

        print("\n" + "=" * 80)

        print("PROCESSING YEAR:", year)

        try:

            records = (
                None
                if args.force
                else load_year(year)
            )

            if records is not None:

                print("CACHE: AVAILABLE")

            else:

                records = collect_year(year)

                save_json(
                    OUTPUT_DIR
                    / f"modis_monthly_{year}.json",
                    records,
                )

            all_records.extend(records)

            print_records(records)

            print("YEAR_STATUS: SUCCESS")

        except Exception as error:

            failed_years.append(year)

            print("YEAR_STATUS: FAILED")

            print("ERROR:", repr(error))

    if all_records:

        export_results(
            all_records,
            args.start_year,
            args.end_year,
        )

    expected_months = (
        args.end_year
        - args.start_year
        + 1
    ) * 12

    print("\n" + "=" * 80)

    print(
        "EXPECTED_MONTHS:",
        expected_months,
    )

    print(
        "COLLECTED_MONTHS:",
        len(all_records),
    )

    for indicator in ("ndvi", "lst"):

        for status in (
            "SUCCESS",
            "LOW_COVERAGE",
            "NO_VALID_PIXELS",
            "NO_DATA",
        ):

            count = sum(
                row[f"{indicator}_status"]
                == status
                for row in all_records
            )

            print(
                f"{indicator.upper()}_{status}:",
                count,
            )

    joint_success = sum(
        row["status"] == "SUCCESS"
        for row in all_records
    )

    print(
        "BOTH_INDICATORS_SUCCESS:",
        joint_success,
    )

    print(
        "FAILED_YEARS:",
        failed_years,
    )

    print(
        "COLLECTION_COMPLETENESS:",
        f"{len(all_records) / expected_months * 100:.2f}%",
    )

    if (
        not failed_years
        and len(all_records) == expected_months
    ):

        print("ALL_TASKS: SUCCESS")

    else:

        print("ALL_TASKS: INCOMPLETE")

        raise SystemExit(1)


if __name__ == "__main__":
    main()
