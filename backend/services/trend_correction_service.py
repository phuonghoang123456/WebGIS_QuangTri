
import numpy as np
import pandas as pd


ALPHA = 0.05

VALID_STATUSES = (
    "SUCCESS",
    "SUCCESS_WITH_WARNING",
)


def benjamini_hochberg(p_values):

    values = np.asarray(
        p_values,
        dtype=float,
    )

    if len(values) == 0:
        return np.array([])

    if not np.isfinite(values).all():
        raise ValueError(
            "Invalid p-values"
        )

    if np.any(
        (values < 0) | (values > 1)
    ):
        raise ValueError(
            "P-values must be between 0 and 1"
        )

    count = len(values)

    order = np.argsort(values)

    sorted_values = values[order]

    ranks = np.arange(
        1,
        count + 1,
    )

    adjusted = (
        sorted_values * count / ranks
    )

    adjusted = np.minimum.accumulate(
        adjusted[::-1]
    )[::-1]

    adjusted = np.clip(
        adjusted,
        0,
        1,
    )

    result = np.empty(
        count,
        dtype=float,
    )

    result[order] = adjusted

    return result


def parse_boolean(value):

    if pd.isna(value):
        return False

    return (
        str(value).strip().lower()
        in ("true", "1", "1.0")
    )


def correct_trend_results(frame):

    result = frame.copy()

    result["p_value"] = pd.to_numeric(
        result["p_value"],
        errors="coerce",
    )

    result["p_value_fdr"] = np.nan

    result["significant_fdr"] = False

    result["trend_fdr"] = (
        "NOT_EVALUATED"
    )

    result["fdr_method"] = (
        "BENJAMINI_HOCHBERG"
    )

    result["fdr_family"] = (
        "ALL_EVALUATED_TRENDS"
    )

    result["fdr_test_count"] = 0

    eligible = (

        result["status"].isin(
            VALID_STATUSES
        )

        & result["p_value"].between(
            0,
            1,
        )
    )

    indices = result.index[
        eligible
    ]

    adjusted = benjamini_hochberg(
        result.loc[
            indices,
            "p_value",
        ].to_numpy()
    )

    result.loc[
        indices,
        "p_value_fdr",
    ] = adjusted

    result.loc[
        indices,
        "fdr_test_count",
    ] = len(indices)

    result.loc[
        indices,
        "significant_fdr",
    ] = adjusted <= ALPHA

    for index in indices:

        row = result.loc[index]

        if not row["significant_fdr"]:

            trend = (
                "NO_SIGNIFICANT_TREND"
            )

        elif row["z"] > 0:

            trend = "INCREASING"

        elif row["z"] < 0:

            trend = "DECREASING"

        else:

            trend = (
                "NO_SIGNIFICANT_TREND"
            )

        result.at[
            index,
            "trend_fdr",
        ] = trend

    return result


def evaluate_interpretation(row):

    if row["status"] not in (
        VALID_STATUSES
    ):

        return "NOT_EVALUATED"

    if pd.isna(
        row.get("p_value_fdr")
    ):

        return "NOT_EVALUATED"

    if row["period_type"] == (
        "SEASONAL_MK"
    ):

        return (
            "SEASONAL_DEPENDENCE_WARNING"
        )

    if parse_boolean(
        row.get(
            "autocorrelation_warning",
            False,
        )
    ):

        return (
            "AUTOCORRELATION_WARNING"
        )

    if pd.isna(
        row.get(
            "lag1_autocorrelation"
        )
    ):

        return (
            "AUTOCORRELATION_UNKNOWN"
        )

    if row["significant_fdr"]:

        return (
            "SIGNIFICANT_AFTER_FDR"
        )

    if row["p_value"] <= ALPHA:

        return (
            "NOT_SIGNIFICANT_AFTER_FDR"
        )

    return "NO_SIGNIFICANT_TREND"


def analyze_corrected_results(frame):

    result = correct_trend_results(
        frame
    )

    result[
        "interpretation_status"
    ] = result.apply(
        evaluate_interpretation,
        axis=1,
    )

    result[
        "requires_statistical_review"
    ] = result[
        "interpretation_status"
    ].isin([

        "SEASONAL_DEPENDENCE_WARNING",

        "AUTOCORRELATION_WARNING",

        "AUTOCORRELATION_UNKNOWN",
    ])

    return result
