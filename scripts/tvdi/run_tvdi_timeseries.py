
import argparse
import hashlib
import json
import time
from pathlib import Path

import pandas as pd

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.tvdi_timeseries_service import (
    REFERENCE_FILE,
    OUTPUT_DIR,
    load_references,
    save_json,
    calculate_monthly_reference_tvdi,
)


ROOT = Path(__file__).resolve().parents[2]

MONTHLY_DIR = (
    ROOT
    / "data"
    / "trends"
    / "monthly"
)

INPUT_FILE = (
    MONTHLY_DIR
    / "monthly_timeseries_2010_2025.csv"
)

TVDI_DIR = (
    ROOT
    / "data"
    / "trends"
    / "tvdi"
)

MAX_RETRIES = 3


def format_value(value):

    if value is None:

        return "N/A"

    return f"{value:.4f}"


def get_reference_signature():

    return hashlib.sha256(
        REFERENCE_FILE.read_bytes()
    ).hexdigest()


def validate_result(result):

    mean = result.get("tvdi_mean")

    coverage = result.get(
        "tvdi_coverage_percent"
    )

    if mean is not None:

        if not 0 <= mean <= 1:

            raise ValueError(
                "Invalid TVDI mean"
            )

    if coverage is not None:

        if not 0 <= coverage <= 100.000001:

            raise ValueError(
                "Invalid TVDI coverage"
            )

    if result.get("tvdi_valid"):

        if (
            mean is None
            or coverage is None
            or coverage < 50
            or result.get("status") != "SUCCESS"
        ):

            raise ValueError(
                "Invalid TVDI quality status"
            )

    classes = result.get(
        "classes", []
    )

    valid_area = result.get(
        "tvdi_valid_area_km2"
    )

    if classes and valid_area is not None:

        class_area = sum(

            item.get("area_km2") or 0

            for item in classes
        )

        tolerance = max(
            0.1,
            valid_area * 0.001,
        )

        if abs(class_area - valid_area) > tolerance:

            raise ValueError(
                "Drought class area mismatch"
            )


def process_period(
    year,
    month,
    coverage,
    reference,
    signature,
    force=False,
):

    path = (

        OUTPUT_DIR

        / f"tvdi_reference_{year}_{month:02d}.json"
    )

    if not force and path.exists():

        try:

            with path.open(
                "r",
                encoding="utf-8",
            ) as file:

                result = json.load(file)

            if (

                result.get("year") == year

                and result.get("month") == month

                and result.get("reference_signature")
                == signature

                and result.get(
                    "joint_coverage_percent"
                ) == coverage

                and result.get("status") != "ERROR"
            ):

                validate_result(result)

                print("CACHE: AVAILABLE")

                return result

        except (
            ValueError,
            TypeError,
            KeyError,
            OSError,
        ):

            pass

    for attempt in range(
        1,
        MAX_RETRIES + 1,
    ):

        try:

            print(
                f"ATTEMPT: {attempt}"
            )

            result = (
                calculate_monthly_reference_tvdi(

                    year,

                    month,

                    coverage,

                    reference,
                )
            )

            result[
                "reference_signature"
            ] = signature

            validate_result(result)

            save_json(
                path,
                result,
            )

            return result

        except Exception as error:

            print(
                "ERROR:",
                repr(error),
            )

            if attempt == MAX_RETRIES:

                raise

            time.sleep(
                5 * attempt
            )


def flatten_result(result):

    row = {

        key: value

        for key, value in result.items()

        if key not in (
            "classes",
            "spatial_statistics",
            "warnings",
        )
    }

    row["warnings"] = " | ".join(
        result.get("warnings", [])
    )

    for item in result.get(
        "classes", []
    ):

        class_id = int(
            item["id"]
        )

        prefix = (
            f"class_{class_id}"
        )

        row[
            f"{prefix}_area_km2"
        ] = item.get(
            "area_km2"
        )

        row[
            f"{prefix}_percent_valid"
        ] = item.get(
            "percent_valid_area"
        )

        row[
            f"{prefix}_percent_total"
        ] = item.get(
            "percent_total_area"
        )

    return row


def export_results(
    records,
    start_year,
    end_year,
):

    name = (
        f"tvdi_timeseries_"
        f"{start_year}_{end_year}"
    )

    json_path = (
        TVDI_DIR / f"{name}.json"
    )

    csv_path = (
        TVDI_DIR / f"{name}.csv"
    )

    save_json(
        json_path,
        records,
    )

    frame = pd.DataFrame([

        flatten_result(row)

        for row in records
    ])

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

    frame = pd.read_csv(
        INPUT_FILE
    )

    if (
        len(frame) != 192
        or frame.duplicated(
            ["year", "month"]
        ).any()
    ):

        raise ValueError(
            "Invalid monthly input dataset"
        )

    references = load_references()

    signature = (
        get_reference_signature()
    )

    frame = frame[

        frame["year"].between(

            args.start_year,

            args.end_year,
        )

    ].sort_values(
        ["year", "month"]
    )

    initialize_gee()

    print("=" * 80)

    print("WEBGIS QUANG TRI")

    print("REFERENCE TVDI TIME SERIES")

    print("=" * 80)

    records = []

    failed_periods = []

    for _, row in frame.iterrows():

        year = int(
            row["year"]
        )

        month = int(
            row["month"]
        )

        coverage = row[
            "joint_coverage_percent"
        ]

        coverage = (

            None

            if pd.isna(coverage)

            else float(coverage)
        )

        reference = references[month]

        period = f"{year}-{month:02d}"

        print("\n" + "-" * 80)

        print("PERIOD:", period)

        print(

            "REFERENCE:",

            reference["reference_id"],
        )

        try:

            result = process_period(

                year,

                month,

                coverage,

                reference,

                signature,

                force=args.force,
            )

            records.append(result)

            print(

                "TVDI_MEAN:",

                format_value(
                    result.get("tvdi_mean")
                ),
            )

            print(

                "TVDI_COVERAGE:",

                format_value(
                    result.get(
                        "tvdi_coverage_percent"
                    )
                ),
            )

            print(

                "SEVERE_DROUGHT_AREA:",

                format_value(
                    result.get(
                        "severe_drought_area_km2"
                    )
                ),
            )

            print(

                "STATUS:",

                result["status"],
            )

        except Exception as error:

            failed_periods.append(
                period
            )

            print(
                "PERIOD_ERROR:",
                repr(error),
            )

    if records:

        export_results(

            records,

            args.start_year,

            args.end_year,
        )

    expected = len(frame)

    print("\n" + "=" * 80)

    print(
        "EXPECTED_MONTHS:",
        expected,
    )

    print(
        "PROCESSED_MONTHS:",
        len(records),
    )

    for status in (

        "SUCCESS",

        "LOW_COVERAGE",

        "NO_VALID_PIXELS",

        "NO_VALID_REFERENCE",
    ):

        count = sum(

            row["status"] == status

            for row in records
        )

        print(
            f"{status}_MONTHS:",
            count,
        )

    valid_count = sum(

        row["tvdi_valid"]

        for row in records
    )

    print(
        "TVDI_VALID_MONTHS:",
        valid_count,
    )

    print(

        "TVDI_VALID_PERCENT:",

        f"{valid_count / expected * 100:.2f}%",
    )

    print(
        "FAILED_PERIODS:",
        failed_periods,
    )

    if (

        not failed_periods

        and len(records) == expected
    ):

        print("ALL_TASKS: SUCCESS")

    else:

        print("ALL_TASKS: INCOMPLETE")

        raise SystemExit(1)


if __name__ == "__main__":
    main()
