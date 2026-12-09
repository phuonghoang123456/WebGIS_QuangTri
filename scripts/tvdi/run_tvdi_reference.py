
import argparse
import time

import pandas as pd

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.tvdi_reference_service import (
    REFERENCE_DIR,
    EDGE_DIR,
    get_eligible_periods,
    build_month_reference,
    save_json,
)


MAX_RETRIES = 3


def format_number(value):

    if value is None:

        return "N/A"

    return f"{value:.6f}"


def print_reference(result):

    regression = (
        result.get("regression")
        or {}
    )

    dry = (
        regression.get("dry_edge")
        or {}
    )

    wet = (
        regression.get("wet_edge")
        or {}
    )

    print("-" * 80)

    print(
        "REFERENCE_ID:",
        result["reference_id"],
    )

    print(
        "STATUS:",
        result["status"],
    )

    print(
        "USED_YEARS:",
        result["used_years"],
    )

    print(
        "YEAR_COUNT:",
        result["year_count"],
    )

    print(
        "SAMPLES_PER_YEAR:",
        result["samples_per_year"],
    )

    print(
        "TOTAL_SAMPLES:",
        result["sample_count"],
    )

    print(
        "VALID_BINS:",
        regression.get(
            "valid_bin_count"
        ),
    )

    print(
        "DRY_R2:",
        format_number(
            dry.get("r2")
        ),
    )

    print(
        "WET_R2:",
        format_number(
            wet.get("r2")
        ),
    )

    print(
        "DRY_RMSE:",
        format_number(
            dry.get("rmse")
        ),
    )

    print(
        "WET_RMSE:",
        format_number(
            wet.get("rmse")
        ),
    )

    print(
        "MINIMUM_GAP:",
        format_number(
            regression.get(
                "minimum_temperature_gap"
            )
        ),
    )

    for warning in result.get(
        "warnings", []
    ):

        print(
            "WARNING:",
            warning,
        )


def flatten_result(result):

    regression = (
        result.get("regression")
        or {}
    )

    dry = (
        regression.get("dry_edge")
        or {}
    )

    wet = (
        regression.get("wet_edge")
        or {}
    )

    return {

        "reference_id": result[
            "reference_id"
        ],

        "month": result["month"],

        "status": result["status"],

        "year_count": result[
            "year_count"
        ],

        "used_years": ",".join(
            map(
                str,
                result["used_years"],
            )
        ),

        "samples_per_year": result[
            "samples_per_year"
        ],

        "sample_count": result[
            "sample_count"
        ],

        "valid_bin_count": (
            regression.get(
                "valid_bin_count"
            )
        ),

        "dry_intercept": dry.get(
            "intercept"
        ),

        "dry_slope": dry.get(
            "slope"
        ),

        "dry_r2": dry.get(
            "r2"
        ),

        "dry_rmse": dry.get(
            "rmse"
        ),

        "dry_mae": dry.get(
            "mae"
        ),

        "wet_intercept": wet.get(
            "intercept"
        ),

        "wet_slope": wet.get(
            "slope"
        ),

        "wet_r2": wet.get(
            "r2"
        ),

        "wet_rmse": wet.get(
            "rmse"
        ),

        "wet_mae": wet.get(
            "mae"
        ),

        "minimum_temperature_gap": (
            regression.get(
                "minimum_temperature_gap"
            )
        ),

        "fitted_ndvi_min": (
            regression.get(
                "fitted_ndvi_min"
            )
        ),

        "fitted_ndvi_max": (
            regression.get(
                "fitted_ndvi_max"
            )
        ),

        "warnings": " | ".join(
            result.get("warnings", [])
        ),
    }


def process_month(
    month,
    eligible,
    force,
):

    for attempt in range(
        1,
        MAX_RETRIES + 1,
    ):

        try:

            print(
                f"MONTH: {month:02d} | "
                f"ATTEMPT: {attempt}"
            )

            return build_month_reference(
                month,
                eligible,
                force=force and attempt == 1,
            )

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


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--month",
        type=int,
        default=None,
    )

    parser.add_argument(
        "--force",
        action="store_true",
    )

    args = parser.parse_args()

    if (
        args.month is not None
        and not 1 <= args.month <= 12
    ):

        parser.error(
            "Month must be between 1 and 12"
        )

    eligible = get_eligible_periods()

    print("=" * 80)

    print("TVDI MONTHLY REFERENCE")

    print(
        "ELIGIBLE_PERIODS:",
        len(eligible),
    )

    print("\nELIGIBLE YEARS BY MONTH:")

    print(

        eligible.groupby("month")
        .size()
        .reindex(
            range(1, 13),
            fill_value=0,
        )
        .to_string()
    )

    initialize_gee()

    months = (

        [args.month]

        if args.month is not None

        else list(range(1, 13))
    )

    results = []

    failed_months = []

    for month in months:

        print("\n" + "=" * 80)

        print(
            "PROCESSING_REFERENCE:",
            f"REF_{month:02d}",
        )

        try:

            result = process_month(
                month,
                eligible,
                args.force,
            )

            save_json(

                EDGE_DIR
                / f"tvdi_reference_{month:02d}.json",

                result,
            )

            results.append(
                result
            )

            print_reference(
                result
            )

        except Exception as error:

            failed_months.append(
                month
            )

            print(
                "REFERENCE_ERROR:",
                repr(error),
            )

    suffix = (

        f"month_{args.month:02d}"

        if args.month is not None

        else "2010_2025"
    )

    json_path = (

        REFERENCE_DIR

        / f"tvdi_reference_{suffix}.json"
    )

    csv_path = (

        REFERENCE_DIR

        / f"tvdi_reference_{suffix}.csv"
    )

    save_json(
        json_path,
        results,
    )

    pd.DataFrame([

        flatten_result(result)

        for result in results

    ]).to_csv(

        csv_path,

        index=False,

        encoding="utf-8-sig",
    )

    success_count = sum(

        result["status"] == "SUCCESS"

        for result in results
    )

    warning_count = sum(

        result["status"] == "FIT_WARNING"

        for result in results
    )

    unusable_count = (

        len(results)

        - success_count

        - warning_count
    )

    print("\n" + "=" * 80)

    print(
        "EXPECTED_REFERENCES:",
        len(months),
    )

    print(
        "PROCESSED_REFERENCES:",
        len(results),
    )

    print(
        "SUCCESS_REFERENCES:",
        success_count,
    )

    print(
        "WARNING_REFERENCES:",
        warning_count,
    )

    print(
        "UNUSABLE_REFERENCES:",
        unusable_count,
    )

    print(
        "FAILED_MONTHS:",
        failed_months,
    )

    print(
        "JSON_FILE:",
        json_path,
    )

    print(
        "CSV_FILE:",
        csv_path,
    )

    if (
        not failed_months
        and len(results) == len(months)
    ):

        print("ALL_TASKS: SUCCESS")

    else:

        print("ALL_TASKS: INCOMPLETE")

        raise SystemExit(1)


if __name__ == "__main__":
    main()
