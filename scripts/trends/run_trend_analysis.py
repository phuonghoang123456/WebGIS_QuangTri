
import json
from pathlib import Path

import pandas as pd

from backend.services.trend_aggregation_service import (
    load_monthly_data,
)

from backend.services.trend_analysis_service import (
    get_annual_trends,
    get_seasonal_trends,
    get_calendar_month_trends,
    get_all_seasonal_mk_trends,
)


ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    ROOT
    / "data"
    / "trends"
    / "results"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


def export_results(
    records,
    filename,
):

    json_path = (
        OUTPUT_DIR / f"{filename}.json"
    )

    csv_path = (
        OUTPUT_DIR / f"{filename}.csv"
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

            if isinstance(value, (list, dict)):

                row[key] = json.dumps(
                    value,
                    ensure_ascii=False,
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


def print_results(
    title,
    frame,
):

    print("\n" + "=" * 100)

    print(title)

    columns = [

        "indicator",

        "period_name",

        "observation_count",

        "sen_slope",

        "p_value",

        "trend",

        "status",
    ]

    print(
        frame[columns].to_string(
            index=False,
            float_format=lambda x: (
                f"{x:.6f}"
            ),
        )
    )


def main():

    print("=" * 100)

    print("WEBGIS QUANG TRI")

    print("MANN-KENDALL AND SEN SLOPE")

    print("PERIOD: 2010-2025")

    monthly = load_monthly_data()

    annual = get_annual_trends()

    seasonal = get_seasonal_trends()

    calendar_month = (
        get_calendar_month_trends(
            monthly
        )
    )

    seasonal_mk = (
        get_all_seasonal_mk_trends(
            monthly
        )
    )

    expected = {

        "annual": 6,

        "seasonal": 12,

        "calendar_month": 72,

        "seasonal_mk": 6,
    }

    actual = {

        "annual": len(annual),

        "seasonal": len(seasonal),

        "calendar_month": len(calendar_month),

        "seasonal_mk": len(seasonal_mk),
    }

    if expected != actual:

        raise ValueError(
            f"Unexpected result counts: {actual}"
        )

    annual_frame = export_results(

        annual,

        "annual_trends_2010_2025",
    )

    seasonal_frame = export_results(

        seasonal,

        "seasonal_trends_2010_2025",
    )

    monthly_frame = export_results(

        calendar_month,

        "calendar_month_trends_2010_2025",
    )

    seasonal_mk_frame = export_results(

        seasonal_mk,

        "seasonal_mk_trends_2010_2025",
    )

    all_records = (

        annual

        + seasonal

        + calendar_month

        + seasonal_mk
    )

    all_frame = export_results(

        all_records,

        "all_trends_2010_2025",
    )

    print_results(

        "ANNUAL TRENDS",

        annual_frame,
    )

    print_results(

        "SEASONAL TRENDS",

        seasonal_frame,
    )

    print_results(

        "CALENDAR MONTH TRENDS",

        monthly_frame,
    )

    print_results(

        "SEASONAL MANN-KENDALL",

        seasonal_mk_frame,
    )

    print("\n" + "=" * 100)

    print("STATUS DISTRIBUTION:")

    print(
        all_frame["status"]
        .value_counts()
        .to_string()
    )

    print("\nTREND DISTRIBUTION:")

    print(
        all_frame["trend"]
        .value_counts()
        .to_string()
    )

    evaluated = all_frame[
        all_frame["status"].isin([
            "SUCCESS",
            "SUCCESS_WITH_WARNING",
        ])
    ]

    significant = evaluated[
        evaluated["significant"].eq(True)
    ]

    print("\n" + "=" * 100)

    print(
        "ANNUAL_TRENDS:",
        len(annual),
    )

    print(
        "SEASONAL_TRENDS:",
        len(seasonal),
    )

    print(
        "CALENDAR_MONTH_TRENDS:",
        len(calendar_month),
    )

    print(
        "SEASONAL_MK_TRENDS:",
        len(seasonal_mk),
    )

    print(
        "TOTAL_TRENDS:",
        len(all_records),
    )

    print(
        "EVALUATED_TRENDS:",
        len(evaluated),
    )

    print(
        "SIGNIFICANT_TRENDS:",
        len(significant),
    )

    print(
        "NOT_EVALUATED_TRENDS:",
        len(all_records) - len(evaluated),
    )

    print("ALL_TASKS: SUCCESS")


if __name__ == "__main__":
    main()
