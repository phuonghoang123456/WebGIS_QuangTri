
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pymannkendall as mk

from scipy.stats import norm, theilslopes

from backend.services.trend_aggregation_service import (
    load_monthly_data,
    INDICATORS,
    SEASONS,
)


ROOT = Path(__file__).resolve().parents[2]

TREND_DIR = ROOT / "data" / "trends"

ANNUAL_FILE = (
    TREND_DIR
    / "annual"
    / "annual_statistics_2010_2025.csv"
)

SEASONAL_FILE = (
    TREND_DIR
    / "seasonal"
    / "seasonal_statistics_2010_2025.csv"
)

ALPHA = 0.05

MIN_OBSERVATIONS = 8

MIN_SEASONAL_GROUPS = 3

START_YEAR = 2010

END_YEAR = 2025


def clean_number(value):

    if value is None:
        return None

    value = float(value)

    if not math.isfinite(value):
        return None

    return value


def prepare_series(years, values):

    frame = pd.DataFrame({
        "year": years,
        "value": values,
    })

    frame["year"] = pd.to_numeric(
        frame["year"],
        errors="coerce",
    )

    frame["value"] = pd.to_numeric(
        frame["value"],
        errors="coerce",
    )

    frame = frame.replace(
        [np.inf, -np.inf],
        np.nan,
    ).dropna()

    frame = frame.sort_values(
        "year"
    )

    if frame["year"].duplicated().any():

        raise ValueError(
            "Duplicate observation years"
        )

    return frame


def get_trend_label(p_value, z_value):

    if p_value is None:
        return "NOT_EVALUATED"

    if p_value > ALPHA:
        return "NO_SIGNIFICANT_TREND"

    if z_value > 0:
        return "INCREASING"

    if z_value < 0:
        return "DECREASING"

    return "NO_SIGNIFICANT_TREND"


def calculate_lag1_autocorrelation(
    years,
    values,
    slope,
):

    if len(values) < MIN_OBSERVATIONS:

        return {
            "lag1_autocorrelation": None,
            "autocorrelation_pair_count": 0,
            "autocorrelation_warning": False,
        }

    residuals = (
        values - slope * years
    )

    adjacent = np.diff(years) == 1

    left = residuals[:-1][adjacent]

    right = residuals[1:][adjacent]

    count = len(left)

    correlation = None

    if (
        count >= 5
        and np.std(left) > 0
        and np.std(right) > 0
    ):

        correlation = clean_number(
            np.corrcoef(left, right)[0, 1]
        )

    warning = (
        correlation is not None
        and abs(correlation) >= 0.3
    )

    return {
        "lag1_autocorrelation": correlation,
        "autocorrelation_pair_count": count,
        "autocorrelation_warning": warning,
    }


def analyze_series(
    years,
    values,
    indicator,
    period_type,
    period_name,
):

    frame = prepare_series(
        years,
        values,
    )

    count = len(frame)

    result = {

        "indicator": indicator,

        "period_type": period_type,

        "period_name": period_name,

        "unit": INDICATORS[indicator]["unit"],

        "method": "MANN_KENDALL",

        "alpha": ALPHA,

        "expected_observations": 16,

        "observation_count": count,

        "completeness_percent": (
            count / 16 * 100
        ),

        "used_years": [
            int(year)
            for year in frame["year"]
        ],

        "missing_years": [
            year
            for year in range(2010, 2026)
            if year not in set(frame["year"])
        ],

        "start_year": None,

        "end_year": None,

        "mean": None,

        "minimum": None,

        "maximum": None,

        "s": None,

        "var_s": None,

        "z": None,

        "p_value": None,

        "kendall_tau": None,

        "sen_slope": None,

        "sen_slope_per_decade": None,

        "slope_ci_lower": None,

        "slope_ci_upper": None,

        "intercept": None,

        "significant": False,

        "trend": "NOT_EVALUATED",

        "lag1_autocorrelation": None,

        "autocorrelation_pair_count": 0,

        "autocorrelation_warning": False,

        "status": "INSUFFICIENT_DATA",

        "warnings": [],
    }

    if count == 0:

        result["status"] = "NO_DATA"

        return result

    x = frame["year"].to_numpy(
        dtype=float
    )

    y = frame["value"].to_numpy(
        dtype=float
    )

    result["start_year"] = int(x[0])

    result["end_year"] = int(x[-1])

    result["mean"] = float(np.mean(y))

    result["minimum"] = float(np.min(y))

    result["maximum"] = float(np.max(y))

    if count < MIN_OBSERVATIONS:

        result["warnings"].append(
            "Fewer than eight observations"
        )

        return result

    if count < 16:

        result["warnings"].append(
            "Incomplete temporal coverage"
        )

    # Mann-Kendall uses chronological order.
    test = mk.original_test(
        y,
        alpha=ALPHA,
    )

    # Sen slope uses actual observation years.
    slope = theilslopes(
        y,
        x,
        alpha=0.95,
    )

    result["s"] = clean_number(
        test.s
    )

    result["var_s"] = clean_number(
        test.var_s
    )

    result["z"] = clean_number(
        test.z
    )

    result["p_value"] = clean_number(
        test.p
    )

    result["kendall_tau"] = clean_number(
        test.Tau
    )

    result["sen_slope"] = clean_number(
        slope.slope
    )

    result["sen_slope_per_decade"] = (
        result["sen_slope"] * 10
    )

    result["slope_ci_lower"] = clean_number(
        slope.low_slope
    )

    result["slope_ci_upper"] = clean_number(
        slope.high_slope
    )

    result["intercept"] = clean_number(
        slope.intercept
    )

    result["significant"] = bool(
        test.p <= ALPHA
    )

    result["trend"] = get_trend_label(
        result["p_value"],
        result["z"],
    )

    result.update(
        calculate_lag1_autocorrelation(
            x,
            y,
            result["sen_slope"],
        )
    )

    if result["autocorrelation_warning"]:

        result["warnings"].append(
            "Potential serial autocorrelation"
        )

    result["status"] = (
        "SUCCESS_WITH_WARNING"
        if result["warnings"]
        else "SUCCESS"
    )

    return result


def get_annual_trends():

    frame = pd.read_csv(
        ANNUAL_FILE
    )

    results = []

    for indicator in INDICATORS:

        selected = frame[
            frame["indicator"].eq(
                indicator
            )
        ]

        results.append(
            analyze_series(
                selected["year"],
                selected["analysis_value"],
                indicator,
                "ANNUAL",
                "YEAR",
            )
        )

    return results


def get_seasonal_trends():

    frame = pd.read_csv(
        SEASONAL_FILE
    )

    results = []

    for indicator in INDICATORS:

        for season in SEASONS:

            selected = frame[

                frame["indicator"].eq(
                    indicator
                )

                & frame["season"].eq(
                    season
                )
            ]

            results.append(
                analyze_series(
                    selected["year"],
                    selected["analysis_value"],
                    indicator,
                    "SEASONAL",
                    season,
                )
            )

    return results


def get_calendar_month_trends(
    frame=None,
):

    if frame is None:
        frame = load_monthly_data()

    results = []

    for indicator, config in INDICATORS.items():

        for month in range(1, 13):

            selected = frame[
                frame["month"].eq(month)
            ]

            result = analyze_series(
                selected["year"],
                selected[config["column"]],
                indicator,
                "CALENDAR_MONTH",
                f"MONTH_{month:02d}",
            )

            result["month"] = month

            results.append(result)

    return results


def get_seasonal_mann_kendall(
    indicator,
    frame=None,
):

    if frame is None:
        frame = load_monthly_data()

    column = INDICATORS[indicator]["column"]

    total_s = 0.0

    total_variance = 0.0

    total_pairs = 0

    total_observations = 0

    slopes = []

    used_months = []

    excluded_months = []

    month_details = []

    for month in range(1, 13):

        selected = frame[
            frame["month"].eq(month)
        ]

        series = prepare_series(
            selected["year"],
            selected[column],
        )

        count = len(series)

        if count < MIN_OBSERVATIONS:

            excluded_months.append(month)

            continue

        x = series["year"].to_numpy(
            dtype=float
        )

        y = series["value"].to_numpy(
            dtype=float
        )

        test = mk.original_test(
            y,
            alpha=ALPHA,
        )

        total_s += float(test.s)

        total_variance += float(
            test.var_s
        )

        total_observations += count

        used_months.append(month)

        month_details.append({
            "month": month,
            "observation_count": count,
            "used_years": [
                int(year) for year in x
            ],
        })

        for i in range(count - 1):

            for j in range(i + 1, count):

                delta_year = x[j] - x[i]

                if delta_year > 0:

                    slopes.append(
                        float(
                            (y[j] - y[i])
                            / delta_year
                        )
                    )

                    total_pairs += 1

    result = {

        "indicator": indicator,

        "period_type": "SEASONAL_MK",

        "period_name": "CALENDAR_MONTH_GROUPS",

        "unit": INDICATORS[indicator]["unit"],

        "method": "SEASONAL_MANN_KENDALL",

        "alpha": ALPHA,

        "expected_observations": 192,

        "observation_count": total_observations,

        "completeness_percent": (
            total_observations / 192 * 100
        ),

        "used_months": used_months,

        "excluded_months": excluded_months,

        "month_details": month_details,

        "season_count": len(used_months),

        "pair_count": total_pairs,

        "s": None,

        "var_s": None,

        "z": None,

        "p_value": None,

        "kendall_tau": None,

        "sen_slope": None,

        "sen_slope_per_decade": None,

        "significant": False,

        "trend": "NOT_EVALUATED",

        "status": "INSUFFICIENT_DATA",

        "warnings": [],
    }

    if (
        len(used_months)
        < MIN_SEASONAL_GROUPS
        or not slopes
    ):

        result["warnings"].append(
            "Insufficient calendar month groups"
        )

        return result

    if total_variance == 0:

        z_value = 0.0

    elif total_s > 0:

        z_value = (
            (total_s - 1)
            / math.sqrt(total_variance)
        )

    elif total_s < 0:

        z_value = (
            (total_s + 1)
            / math.sqrt(total_variance)
        )

    else:

        z_value = 0.0

    p_value = float(
        2 * norm.sf(abs(z_value))
    )

    sen_slope = float(
        np.median(slopes)
    )

    result["s"] = total_s

    result["var_s"] = total_variance

    result["z"] = z_value

    result["p_value"] = p_value

    result["kendall_tau"] = (
        total_s / total_pairs
        if total_pairs else None
    )

    result["sen_slope"] = sen_slope

    result["sen_slope_per_decade"] = (
        sen_slope * 10
    )

    result["significant"] = (
        p_value <= ALPHA
    )

    result["trend"] = get_trend_label(
        p_value,
        z_value,
    )

    if excluded_months:

        result["warnings"].append(
            "Some calendar months were excluded"
        )

    result["warnings"].append(
        "Unadjusted variance assumes independence "
        "between calendar month groups"
    )

    result["status"] = (
        "SUCCESS_WITH_WARNING"
    )

    return result


def get_all_seasonal_mk_trends(
    frame=None,
):

    if frame is None:
        frame = load_monthly_data()

    return [

        get_seasonal_mann_kendall(
            indicator,
            frame,
        )

        for indicator in INDICATORS
    ]
