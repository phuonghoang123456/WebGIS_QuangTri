
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

TREND_DIR = ROOT / "data" / "trends"

MONTHLY_DIR = TREND_DIR / "monthly"

MONTHLY_FILE = (
    MONTHLY_DIR
    / "monthly_timeseries_2010_2025.csv"
)

TVDI_FILE = (
    TREND_DIR
    / "tvdi"
    / "tvdi_timeseries_2010_2025.csv"
)


def read_data(path):

    if not path.is_file():
        raise FileNotFoundError(path)

    frame = pd.read_csv(path)

    if len(frame) != 192:
        raise ValueError(
            f"Expected 192 records: {path.name}"
        )

    if frame.duplicated(["year", "month"]).any():
        raise ValueError(
            f"Duplicate periods: {path.name}"
        )

    expected = {
        (year, month)
        for year in range(2010, 2026)
        for month in range(1, 13)
    }

    actual = set(
        zip(frame["year"], frame["month"])
    )

    if actual != expected:
        raise ValueError(
            f"Invalid periods: {path.name}"
        )

    return frame


def main():

    monthly = read_data(MONTHLY_FILE)

    tvdi = read_data(TVDI_FILE)

    columns = [
        "year",
        "month",
        "reference_id",
        "reference_status",
        "tvdi_mean",
        "tvdi_min",
        "tvdi_max",
        "tvdi_std_dev",
        "tvdi_coverage_percent",
        "tvdi_valid_area_km2",
        "tvdi_missing_area_km2",
        "clipped_area_percent",
        "severe_drought_area_km2",
        "severe_drought_percent_valid",
        "severe_drought_percent_total",
        "tvdi_valid",
        "status",
    ]

    tvdi = tvdi[columns].rename(
        columns={
            "status": "tvdi_status"
        }
    )

    tvdi["tvdi_valid"] = (
        tvdi["tvdi_valid"]
        .astype(str)
        .str.strip()
        .str.lower()
        .eq("true")
    )

    # Remove old placeholder TVDI columns.
    overlapping = [
        column
        for column in tvdi.columns
        if column in monthly.columns
        and column not in ("year", "month")
    ]

    monthly = monthly.drop(
        columns=overlapping
    )

    frame = monthly.merge(
        tvdi,
        on=["year", "month"],
        how="left",
        validate="one_to_one",
    )

    frame["tvdi_valid"] = (
        frame["tvdi_valid"]
        & frame["tvdi_mean"].between(0, 1)
        & frame["tvdi_coverage_percent"].ge(50)
        & frame["tvdi_status"].eq("SUCCESS")
    )

    # Preserve raw values and create
    # quality-filtered analysis columns.
    indicators = {
        "temperature_c": "temperature_valid",
        "rainfall_mm": "rainfall_valid",
        "soil_moisture": "soil_moisture_valid",
        "ndvi_mean": "ndvi_valid",
        "lst_mean": "lst_valid",
        "tvdi_mean": "tvdi_valid",
    }

    for value_column, valid_column in indicators.items():

        valid = (
            frame[valid_column]
            .astype(str)
            .str.strip()
            .str.lower()
            .eq("true")
        )

        frame[valid_column] = valid

        frame[f"{value_column}_analysis"] = (
            frame[value_column].where(valid)
        )

    frame = frame.sort_values(
        ["year", "month"]
    ).reset_index(drop=True)

    csv_path = (
        MONTHLY_DIR
        / "monthly_timeseries_complete_2010_2025.csv"
    )

    json_path = (
        MONTHLY_DIR
        / "monthly_timeseries_complete_2010_2025.json"
    )

    frame.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig",
    )

    frame.to_json(
        json_path,
        orient="records",
        force_ascii=False,
        indent=4,
    )

    print("=" * 80)

    print("COMPLETE MONTHLY TIME SERIES")

    print("TOTAL_MONTHS:", len(frame))

    for value_column, valid_column in indicators.items():

        count = int(
            frame[valid_column].sum()
        )

        print(
            f"{valid_column.upper()}:",
            count,
            "/",
            len(frame),
        )

    print("\nTVDI STATUS:")

    print(
        frame["tvdi_status"]
        .value_counts()
        .to_string()
    )

    print("\nCSV_FILE:", csv_path)

    print("JSON_FILE:", json_path)

    print("ALL_TASKS: SUCCESS")


if __name__ == "__main__":
    main()
