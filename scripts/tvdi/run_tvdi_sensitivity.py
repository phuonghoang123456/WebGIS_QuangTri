
import json
import math

from pathlib import Path

import pandas as pd

from backend.services.tvdi_sensitivity_service import (
    evaluate_sensitivity,
)


ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data" / "tvdi"

OUTPUT_DIR = DATA_DIR / "sensitivity"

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


def format_number(value, digits=4):
    if value is None:
        return "N/A"

    return f"{value:.{digits}f}"


def load_samples(year, month):
    path = DATA_DIR / (
        f"ndvi_lst_samples_{year}_{month:02d}.csv"
    )

    if not path.is_file():
        raise FileNotFoundError(path)

    dataframe = pd.read_csv(path)

    required = {"ndvi", "lst"}

    if not required.issubset(
        dataframe.columns
    ):
        raise ValueError(
            "Missing NDVI or LST columns"
        )

    dataframe = dataframe[
        ["ndvi", "lst"]
    ].copy()

    for column in ("ndvi", "lst"):

        dataframe[column] = pd.to_numeric(
            dataframe[column],
            errors="coerce",
        )

    dataframe = dataframe.dropna()

    samples = []

    for row in dataframe.to_dict(
        orient="records"
    ):

        ndvi = float(row["ndvi"])
        lst = float(row["lst"])

        if not math.isfinite(ndvi):
            continue

        if not math.isfinite(lst):
            continue

        if not 0.1 <= ndvi <= 1.0:
            continue

        samples.append({
            "ndvi": ndvi,
            "lst": lst,
        })

    return samples


def load_coverage(year, month):
    path = DATA_DIR / (
        f"tvdi_regression_{year}_{month:02d}.json"
    )

    with path.open(
        "r",
        encoding="utf-8",
    ) as file:
        result = json.load(file)

    return result["sampling"][
        "joint_coverage_percent"
    ]


def evaluate_period(year, month):
    period = f"{year}-{month:02d}"

    print("\n" + "=" * 80)
    print("PERIOD:", period)

    samples = load_samples(
        year,
        month,
    )

    coverage = load_coverage(
        year,
        month,
    )

    print("SAMPLE_COUNT:", len(samples))
    print("JOINT_COVERAGE:", coverage)

    if not samples:
        raise ValueError(
            "No valid samples"
        )

    result = evaluate_sensitivity(
        samples
    )

    result["period"] = period
    result["year"] = year
    result["month"] = month

    result["joint_coverage_percent"] = (
        coverage
    )

    result["low_coverage"] = (
        coverage < 50
    )

    assert result[
        "configuration_count"
    ] == 12

    assert len(result["results"]) == 12

    rows = []

    for row in result["results"]:

        print(
            row["config_id"],
            "| BINS:", row["bin_count"],
            "| P:", row["wet_percentile"],
            "/", row["dry_percentile"],
            "| STATUS:", row["status"],
            "| DRY_R2:", format_number(
                row["dry_r2"]
            ),
            "| WET_R2:", format_number(
                row["wet_r2"]
            ),
            "| TVDI:", format_number(
                row["mean_tvdi"]
            ),
            "| MAE_DIFF:", format_number(
                row["mae_difference"]
            ),
        )

        flat_row = {
            key: value

            for key, value in row.items()

            if key not in (
                "regression",
                "warnings",
            )
        }

        flat_row.update({
            "period": period,

            "year": year,

            "month": month,

            "joint_coverage_percent": coverage,

            "low_coverage": coverage < 50,

            "warnings": " | ".join(
                row["warnings"]
            ),
        })

        rows.append(flat_row)

    json_path = OUTPUT_DIR / (
        f"tvdi_sensitivity_{year}_{month:02d}.json"
    )

    with json_path.open(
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

    csv_path = OUTPUT_DIR / (
        f"tvdi_sensitivity_{year}_{month:02d}.csv"
    )

    pd.DataFrame(rows).to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig",
    )

    print(
        "SUCCESS_CONFIGURATIONS:",
        result["successful_configurations"],
    )

    print(
        "WARNING_CONFIGURATIONS:",
        result["warning_configurations"],
    )

    print(
        "UNUSABLE_CONFIGURATIONS:",
        result["unusable_configurations"],
    )

    print("RESULT_FILE:", json_path)

    return rows


def main():
    print("=" * 80)
    print("WEBGIS QUANG TRI")
    print("TVDI PARAMETER SENSITIVITY ANALYSIS")
    print("=" * 80)

    all_rows = []

    passed = 0
    failed = 0

    for year, month in PERIODS:

        try:
            rows = evaluate_period(
                year,
                month,
            )

            all_rows.extend(rows)

            passed += 1

            print("PERIOD_RESULT: SUCCESS")

        except Exception as error:

            failed += 1

            print("PERIOD_RESULT: FAILED")
            print("ERROR:", repr(error))

    if all_rows:

        dataframe = pd.DataFrame(
            all_rows
        )

        output_file = OUTPUT_DIR / (
            "tvdi_sensitivity_all.csv"
        )

        dataframe.to_csv(
            output_file,
            index=False,
            encoding="utf-8-sig",
        )

        print("\nCOMBINED_FILE:", output_file)

        print("\nCONFIGURATION STATUS:")

        print(
            dataframe["status"]
            .value_counts()
            .to_string()
        )

    print("\n" + "=" * 80)

    print("TOTAL_PERIODS:", len(PERIODS))
    print("PASSED_PERIODS:", passed)
    print("FAILED_PERIODS:", failed)

    print(
        "TOTAL_CONFIGURATIONS:",
        len(all_rows),
    )

    if failed == 0 and len(all_rows) == 48:

        print("ALL_TASKS: SUCCESS")

    else:

        print("ALL_TASKS: FAILED")

        raise SystemExit(1)


if __name__ == "__main__":
    main()
