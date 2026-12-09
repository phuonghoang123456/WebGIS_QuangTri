
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

MONTHLY_DIR = ROOT / "data" / "trends" / "monthly"

CLIMATE_FILE = (
    MONTHLY_DIR / "climate_monthly_2010_2025.csv"
)

MODIS_FILE = (
    MONTHLY_DIR / "modis_monthly_2010_2025.csv"
)

QUALITY_FILE = (
    ROOT
    / "data"
    / "quality"
    / "data_completeness_2010_2025.csv"
)

MIN_COVERAGE = 50.0


def read_data(path):

    if not path.is_file():
        raise FileNotFoundError(path)

    frame = pd.read_csv(path)

    if frame.duplicated(["year", "month"]).any():
        raise ValueError(
            f"Duplicate periods: {path.name}"
        )

    print(
        f"INPUT_FILE: {path.name} | "
        f"RECORDS: {len(frame)}"
    )

    return frame


def main():

    climate = read_data(CLIMATE_FILE)

    modis = read_data(MODIS_FILE)

    quality = read_data(QUALITY_FILE)

    periods = pd.date_range(
        "2010-01-01",
        "2025-12-01",
        freq="MS",
    )

    frame = pd.DataFrame({
        "year": periods.year,
        "month": periods.month,
        "period": periods.strftime("%Y-%m"),
    })

    climate = climate[[
        "year",
        "month",
        "expected_days",
        "temperature_c",
        "rainfall_mm",
        "soil_moisture",
        "era5_image_count",
        "chirps_image_count",
        "status",
    ]].rename(columns={
        "status": "climate_status",
    })

    modis = modis[[
        "year",
        "month",
        "ndvi_mean",
        "lst_mean",
        "ndvi_coverage_percent",
        "lst_coverage_percent",
        "ndvi_status",
        "lst_status",
    ]]

    quality = quality[[
        "year",
        "month",
        "coverage_percent",
        "paired_pixel_count",
        "ndvi_mean",
        "lst_mean",
        "status",
    ]].rename(columns={
        "coverage_percent": "joint_coverage_percent",
        "ndvi_mean": "joint_ndvi_mean",
        "lst_mean": "joint_lst_mean",
        "status": "joint_quality_status",
    })

    frame = frame.merge(
        climate,
        on=["year", "month"],
        how="left",
        validate="one_to_one",
    )

    frame = frame.merge(
        modis,
        on=["year", "month"],
        how="left",
        validate="one_to_one",
    )

    frame = frame.merge(
        quality,
        on=["year", "month"],
        how="left",
        validate="one_to_one",
    )

    frame["temperature_valid"] = (
        frame["temperature_c"].notna()
        & frame["era5_image_count"].eq(1)
    )

    frame["rainfall_valid"] = (
        frame["rainfall_mm"].notna()
        & frame["rainfall_mm"].ge(0)
        & frame["chirps_image_count"].eq(
            frame["expected_days"]
        )
    )

    frame["soil_moisture_valid"] = (
        frame["soil_moisture"].notna()
        & frame["soil_moisture"].between(0, 1)
        & frame["era5_image_count"].eq(1)
    )

    frame["ndvi_valid"] = (
        frame["ndvi_mean"].between(-1, 1)
        & frame["ndvi_coverage_percent"].ge(
            MIN_COVERAGE
        )
        & frame["ndvi_status"].eq("SUCCESS")
    )

    frame["lst_valid"] = (
        frame["lst_mean"].notna()
        & frame["lst_coverage_percent"].ge(
            MIN_COVERAGE
        )
        & frame["lst_status"].eq("SUCCESS")
    )

    frame["joint_valid"] = (
        frame["joint_coverage_percent"].ge(
            MIN_COVERAGE
        )
        & frame["joint_quality_status"].eq(
            "SUCCESS"
        )
    )

    # TVDI will be calculated in the next step.
    frame["tvdi_mean"] = float("nan")

    frame["tvdi_valid"] = False

    frame["tvdi_status"] = "NOT_CALCULATED"

    output_csv = (
        MONTHLY_DIR
        / "monthly_timeseries_2010_2025.csv"
    )

    output_json = (
        MONTHLY_DIR
        / "monthly_timeseries_2010_2025.json"
    )

    frame.to_csv(
        output_csv,
        index=False,
        encoding="utf-8-sig",
    )

    frame.to_json(
        output_json,
        orient="records",
        force_ascii=False,
        indent=4,
    )

    print("=" * 80)

    print("TOTAL_MONTHS:", len(frame))

    for indicator in (
        "temperature",
        "rainfall",
        "soil_moisture",
        "ndvi",
        "lst",
        "joint",
        "tvdi",
    ):

        count = int(
            frame[f"{indicator}_valid"].sum()
        )

        print(
            f"{indicator.upper()}_VALID:",
            count,
            "/",
            len(frame),
        )

    print("CSV_FILE:", output_csv)

    print("JSON_FILE:", output_json)

    print("ALL_TASKS: SUCCESS")


if __name__ == "__main__":
    main()
