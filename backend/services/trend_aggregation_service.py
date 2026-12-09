
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

TREND_DIR = ROOT / "data" / "trends"

MONTHLY_FILE = (
    TREND_DIR
    / "monthly"
    / "monthly_timeseries_complete_2010_2025.csv"
)

START_YEAR = 2010
END_YEAR = 2025

SEASONS = {
    "DRY": {
        "name": "Mua kho",
        "months": list(range(1, 9)),
    },
    "RAINY": {
        "name": "Mua mua",
        "months": list(range(9, 13)),
    },
}

INDICATORS = {
    "temperature": {
        "column": "temperature_c_analysis",
        "method": "weighted_mean",
        "unit": "C",
    },
    "rainfall": {
        "column": "rainfall_mm_analysis",
        "method": "sum",
        "unit": "mm",
    },
    "soil_moisture": {
        "column": "soil_moisture_analysis",
        "method": "weighted_mean",
        "unit": "m3/m3",
    },
    "ndvi": {
        "column": "ndvi_mean_analysis",
        "method": "mean",
        "unit": "dimensionless",
    },
    "lst": {
        "column": "lst_mean_analysis",
        "method": "mean",
        "unit": "C",
    },
    "tvdi": {
        "column": "tvdi_mean_analysis",
        "method": "mean",
        "unit": "dimensionless",
    },
}


def load_monthly_data():

    if not MONTHLY_FILE.is_file():
        raise FileNotFoundError(
            MONTHLY_FILE
        )

    frame = pd.read_csv(
        MONTHLY_FILE
    )

    if len(frame) != 192:
        raise ValueError(
            "Expected 192 monthly records"
        )

    if frame.duplicated(
        ["year", "month"]
    ).any():
        raise ValueError(
            "Duplicate monthly periods"
        )

    expected = {
        (year, month)
        for year in range(2010, 2026)
        for month in range(1, 13)
    }

    actual = set(
        zip(
            frame["year"],
            frame["month"],
        )
    )

    if actual != expected:
        raise ValueError(
            "Invalid monthly periods"
        )

    frame["date"] = pd.to_datetime({
        "year": frame["year"],
        "month": frame["month"],
        "day": 1,
    })

    frame["days_in_month"] = (
        frame["date"]
        .dt.days_in_month
    )

    for config in INDICATORS.values():

        column = config["column"]

        frame[column] = pd.to_numeric(
            frame[column],
            errors="coerce",
        )

        frame[column] = frame[column].replace(
            [np.inf, -np.inf],
            np.nan,
        )

    return frame.sort_values(
        ["year", "month"]
    ).reset_index(drop=True)


def aggregate_indicator(
    frame,
    indicator,
    expected_months,
):

    config = INDICATORS[indicator]

    column = config["column"]

    expected_months = sorted(
        expected_months
    )

    selected = frame[
        frame["month"].isin(
            expected_months
        )
    ].copy()

    valid = selected[
        selected[column].notna()
    ].copy()

    valid_months = sorted(
        int(month)
        for month in valid["month"]
    )

    missing_months = [
        month
        for month in expected_months
        if month not in valid_months
    ]

    expected_count = len(
        expected_months
    )

    valid_count = len(valid)

    completeness = (
        valid_count
        / expected_count
        * 100
    )

    result = {
        "indicator": indicator,
        "unit": config["unit"],
        "method": config["method"],
        "expected_month_count": expected_count,
        "valid_month_count": valid_count,
        "valid_months": valid_months,
        "missing_months": missing_months,
        "completeness_percent": completeness,
        "observed_value": None,
        "analysis_value": None,
        "minimum": None,
        "maximum": None,
        "std_dev": None,
        "status": "NO_DATA",
        "trend_eligible": False,
    }

    if valid_count == 0:
        return result

    values = valid[column].to_numpy(
        dtype=float
    )

    if config["method"] == "sum":

        observed_value = float(
            np.sum(values)
        )

    elif config["method"] == "weighted_mean":

        weights = valid[
            "days_in_month"
        ].to_numpy(dtype=float)

        observed_value = float(
            np.average(
                values,
                weights=weights,
            )
        )

    else:

        observed_value = float(
            np.mean(values)
        )

    result["observed_value"] = (
        observed_value
    )

    result["minimum"] = float(
        np.min(values)
    )

    result["maximum"] = float(
        np.max(values)
    )

    result["std_dev"] = float(
        np.std(values, ddof=0)
    )

    if valid_count == expected_count:

        result["status"] = "SUCCESS"

        result["analysis_value"] = (
            observed_value
        )

        result["trend_eligible"] = True

    else:

        result["status"] = (
            "INCOMPLETE"
        )

    return result


def get_annual_statistics(frame=None):

    if frame is None:
        frame = load_monthly_data()

    results = []

    for year in range(
        START_YEAR,
        END_YEAR + 1,
    ):

        yearly = frame[
            frame["year"].eq(year)
        ]

        for indicator in INDICATORS:

            result = aggregate_indicator(
                yearly,
                indicator,
                list(range(1, 13)),
            )

            result["year"] = year

            result["period"] = str(year)

            result["period_type"] = "ANNUAL"

            results.append(result)

    return results


def get_seasonal_statistics(frame=None):

    if frame is None:
        frame = load_monthly_data()

    results = []

    for year in range(
        START_YEAR,
        END_YEAR + 1,
    ):

        yearly = frame[
            frame["year"].eq(year)
        ]

        for season_id, season in SEASONS.items():

            for indicator in INDICATORS:

                result = aggregate_indicator(
                    yearly,
                    indicator,
                    season["months"],
                )

                result["year"] = year

                result["season"] = season_id

                result["season_name"] = (
                    season["name"]
                )

                result["period"] = (
                    f"{year}-{season_id}"
                )

                result["period_type"] = (
                    "SEASONAL"
                )

                results.append(result)

    return results


def get_calendar_month_statistics(
    frame=None,
):

    if frame is None:
        frame = load_monthly_data()

    results = []

    for month in range(1, 13):

        selected = frame[
            frame["month"].eq(month)
        ]

        for indicator, config in INDICATORS.items():

            column = config["column"]

            valid = selected[
                selected[column].notna()
            ]

            values = valid[column].to_numpy(
                dtype=float
            )

            count = len(values)

            results.append({

                "month": month,

                "indicator": indicator,

                "unit": config["unit"],

                "expected_year_count": 16,

                "valid_year_count": count,

                "valid_years": [
                    int(year)
                    for year in valid["year"]
                ],

                "completeness_percent": (
                    count / 16 * 100
                ),

                "mean": (
                    float(np.mean(values))
                    if count else None
                ),

                "minimum": (
                    float(np.min(values))
                    if count else None
                ),

                "maximum": (
                    float(np.max(values))
                    if count else None
                ),

                "std_dev": (
                    float(np.std(values))
                    if count else None
                ),

                "status": (
                    "SUCCESS"
                    if count == 16
                    else "INCOMPLETE"
                    if count > 0
                    else "NO_DATA"
                ),
            })

    return results
