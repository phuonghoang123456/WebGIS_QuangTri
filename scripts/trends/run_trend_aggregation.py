
import json
from pathlib import Path

import pandas as pd

from backend.services.trend_aggregation_service import (
    load_monthly_data,
    get_annual_statistics,
    get_seasonal_statistics,
    get_calendar_month_statistics,
)


ROOT = Path(__file__).resolve().parents[2]

TREND_DIR = ROOT / "data" / "trends"

ANNUAL_DIR = TREND_DIR / "annual"

SEASONAL_DIR = TREND_DIR / "seasonal"

RESULT_DIR = TREND_DIR / "results"

for directory in (
    ANNUAL_DIR,
    SEASONAL_DIR,
    RESULT_DIR,
):

    directory.mkdir(
        parents=True,
        exist_ok=True,
    )


def export_records(
    records,
    directory,
    filename,
):

    json_path = (
        directory / f"{filename}.json"
    )

    csv_path = (
        directory / f"{filename}.csv"
    )

    with json_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            records,
            file,
            ensure_ascii=False,
            indent=4,
            allow_nan=False,
        )

    rows = []

    for record in records:

        row = record.copy()

        for key, value in row.items():

            if isinstance(value, list):

                row[key] = ",".join(
                    map(str, value)
                )

        rows.append(row)

    frame = pd.DataFrame(rows)

    frame.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig",
    )

    print("CSV_FILE:", csv_path)

    print("JSON_FILE:", json_path)

    return frame


def print_annual_summary(frame):

    print("\n" + "=" * 80)

    print("ANNUAL STATISTICS")

    summary = (
        frame.groupby("indicator")
        ["status"]
        .value_counts()
        .unstack(fill_value=0)
        .reindex(
            columns=[
                "SUCCESS",
                "INCOMPLETE",
                "NO_DATA",
            ],
            fill_value=0,
        )
    )

    print(summary.to_string())

    print("\nANNUAL TREND ELIGIBLE:")

    print(
        frame.groupby("indicator")
        ["trend_eligible"]
        .sum()
        .to_string()
    )


def print_seasonal_summary(frame):

    print("\n" + "=" * 80)

    print("SEASONAL STATISTICS")

    summary = (
        frame.groupby([
            "indicator",
            "season",
        ])["status"]
        .value_counts()
        .unstack(fill_value=0)
        .reindex(
            columns=[
                "SUCCESS",
                "INCOMPLETE",
                "NO_DATA",
            ],
            fill_value=0,
        )
    )

    print(summary.to_string())

    print("\nSEASONAL TREND ELIGIBLE:")

    print(
        frame.groupby([
            "indicator",
            "season",
        ])["trend_eligible"]
        .sum()
        .to_string()
    )


def print_monthly_summary(frame):

    print("\n" + "=" * 80)

    print("CALENDAR MONTH STATISTICS")

    summary = frame.pivot(
        index="month",
        columns="indicator",
        values="valid_year_count",
    )

    print(summary.to_string())


def main():

    print("=" * 80)

    print("WEBGIS QUANG TRI")

    print("TREND AGGREGATION 2010-2025")

    frame = load_monthly_data()

    print(
        "INPUT_MONTHS:",
        len(frame),
    )

    annual = get_annual_statistics(
        frame
    )

    seasonal = get_seasonal_statistics(
        frame
    )

    monthly = get_calendar_month_statistics(
        frame
    )

    if len(annual) != 96:
        raise ValueError(
            "Invalid annual record count"
        )

    if len(seasonal) != 192:
        raise ValueError(
            "Invalid seasonal record count"
        )

    if len(monthly) != 72:
        raise ValueError(
            "Invalid calendar month record count"
        )

    annual_frame = export_records(
        annual,
        ANNUAL_DIR,
        "annual_statistics_2010_2025",
    )

    seasonal_frame = export_records(
        seasonal,
        SEASONAL_DIR,
        "seasonal_statistics_2010_2025",
    )

    monthly_frame = export_records(
        monthly,
        RESULT_DIR,
        "calendar_month_statistics_2010_2025",
    )

    print_annual_summary(
        annual_frame
    )

    print_seasonal_summary(
        seasonal_frame
    )

    print_monthly_summary(
        monthly_frame
    )

    print("\n" + "=" * 80)

    print(
        "ANNUAL_RECORDS:",
        len(annual),
    )

    print(
        "SEASONAL_RECORDS:",
        len(seasonal),
    )

    print(
        "CALENDAR_MONTH_RECORDS:",
        len(monthly),
    )

    print(
        "TOTAL_RECORDS:",
        len(annual)
        + len(seasonal)
        + len(monthly),
    )

    print("ALL_TASKS: SUCCESS")


if __name__ == "__main__":
    main()
