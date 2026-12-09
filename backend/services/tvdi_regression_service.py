
import numpy as np

from sklearn.linear_model import LinearRegression

from sklearn.metrics import (
    r2_score,
    mean_squared_error,
    mean_absolute_error,
)


DEFAULT_BIN_COUNT = 20
DEFAULT_WET_PERCENTILE = 5
DEFAULT_DRY_PERCENTILE = 95
MIN_SAMPLES_PER_BIN = 30
MIN_VALID_BINS = 6


def fit_linear_edge(x_values, y_values):
    x = np.asarray(
        x_values, dtype=float
    ).reshape(-1, 1)

    y = np.asarray(y_values, dtype=float)

    if len(x) < 2:
        raise ValueError(
            "Insufficient regression points"
        )

    if np.ptp(x) <= 0:
        raise ValueError(
            "NDVI values have no variation"
        )

    model = LinearRegression()
    model.fit(x, y)

    predicted = model.predict(x)

    r2 = (
        float(r2_score(y, predicted))
        if np.ptp(y) > 0
        else None
    )

    return {
        "intercept": float(model.intercept_),
        "slope": float(model.coef_[0]),
        "r2": r2,
        "rmse": float(
            np.sqrt(
                mean_squared_error(y, predicted)
            )
        ),
        "mae": float(
            mean_absolute_error(y, predicted)
        ),
        "point_count": len(y),
        "predicted_values": [
            float(value)
            for value in predicted
        ],
    }


def fit_tvdi_edges(
    samples,
    bin_count=DEFAULT_BIN_COUNT,
    wet_percentile=DEFAULT_WET_PERCENTILE,
    dry_percentile=DEFAULT_DRY_PERCENTILE,
    min_samples_per_bin=MIN_SAMPLES_PER_BIN,
    min_valid_bins=MIN_VALID_BINS,
    min_ndvi=0.1,
    max_ndvi=1.0,
):
    if not 2 <= bin_count <= 100:
        raise ValueError(
            "Invalid NDVI bin count"
        )

    if not (
        0 <= wet_percentile
        < dry_percentile <= 100
    ):
        raise ValueError(
            "Invalid percentile configuration"
        )

    if not -1 <= min_ndvi < max_ndvi <= 1:
        raise ValueError(
            "Invalid NDVI range"
        )

    if min_samples_per_bin < 2:
        raise ValueError(
            "Invalid minimum samples per bin"
        )

    if not 2 <= min_valid_bins <= bin_count:
        raise ValueError(
            "Invalid minimum valid bins"
        )

    clean_samples = []

    for row in samples:
        try:
            ndvi = float(row["ndvi"])
            lst = float(row["lst"])

        except (
            KeyError,
            TypeError,
            ValueError,
        ):
            continue

        if not np.isfinite(ndvi):
            continue

        if not np.isfinite(lst):
            continue

        if not min_ndvi <= ndvi <= max_ndvi:
            continue

        clean_samples.append((ndvi, lst))

    base_result = {
        "bin_count": bin_count,
        "wet_percentile": wet_percentile,
        "dry_percentile": dry_percentile,
        "minimum_samples_per_bin": (
            min_samples_per_bin
        ),
        "minimum_valid_bins": min_valid_bins,
        "sample_count": len(clean_samples),
        "minimum_ndvi": min_ndvi,
        "maximum_ndvi": max_ndvi,
    }

    if not clean_samples:
        return {
            **base_result,
            "status": "NO_VALID_PIXELS",
            "valid_bin_count": 0,
            "bins": [],
            "dry_edge": None,
            "wet_edge": None,
        }

    array = np.asarray(
        clean_samples,
        dtype=float,
    )

    ndvi_values = array[:, 0]
    lst_values = array[:, 1]

    boundaries = np.linspace(
        min_ndvi,
        max_ndvi,
        bin_count + 1,
    )

    bins = []

    for index in range(bin_count):

        lower = boundaries[index]
        upper = boundaries[index + 1]

        if index == bin_count - 1:
            mask = (
                (ndvi_values >= lower)
                & (ndvi_values <= upper)
            )
        else:
            mask = (
                (ndvi_values >= lower)
                & (ndvi_values < upper)
            )

        group_ndvi = ndvi_values[mask]
        group_lst = lst_values[mask]

        count = len(group_lst)

        valid = count >= min_samples_per_bin

        row = {
            "bin_index": index + 1,
            "ndvi_lower": float(lower),
            "ndvi_upper": float(upper),
            "sample_count": count,
            "valid": valid,

            "ndvi_center": (
                float(np.mean(group_ndvi))
                if count > 0
                else None
            ),

            "wet_lst": (
                float(
                    np.percentile(
                        group_lst,
                        wet_percentile,
                    )
                )
                if valid
                else None
            ),

            "dry_lst": (
                float(
                    np.percentile(
                        group_lst,
                        dry_percentile,
                    )
                )
                if valid
                else None
            ),
        }

        bins.append(row)

    valid_bins = [
        row for row in bins
        if row["valid"]
    ]

    base_result.update({
        "valid_bin_count": len(valid_bins),
        "invalid_bin_count": (
            bin_count - len(valid_bins)
        ),
        "bins": bins,
    })

    if len(valid_bins) < min_valid_bins:
        return {
            **base_result,
            "status": "INSUFFICIENT_BINS",
            "dry_edge": None,
            "wet_edge": None,
        }

    x = [
        row["ndvi_center"]
        for row in valid_bins
    ]

    dry_y = [
        row["dry_lst"]
        for row in valid_bins
    ]

    wet_y = [
        row["wet_lst"]
        for row in valid_bins
    ]

    dry_edge = fit_linear_edge(x, dry_y)
    wet_edge = fit_linear_edge(x, wet_y)

    fitted_min = float(min(x))
    fitted_max = float(max(x))

    grid = np.linspace(
        fitted_min,
        fitted_max,
        100,
    )

    dry_grid = (
        dry_edge["intercept"]
        + dry_edge["slope"] * grid
    )

    wet_grid = (
        wet_edge["intercept"]
        + wet_edge["slope"] * grid
    )

    minimum_gap = float(
        np.min(dry_grid - wet_grid)
    )

    warnings = []

    if dry_edge["slope"] >= 0:
        warnings.append(
            "Dry edge has non-negative slope"
        )

    if minimum_gap <= 0:
        warnings.append(
            "Dry and wet edges intersect "
            "within the fitted NDVI range"
        )

    if 0 < minimum_gap < 1:
        warnings.append(
            "Small temperature separation "
            "between fitted edges"
        )

    if fitted_max - fitted_min < 0.2:
        warnings.append(
            "Narrow fitted NDVI range"
        )

    for name, edge in (
        ("Dry", dry_edge),
        ("Wet", wet_edge),
    ):
        if edge["r2"] is None:
            warnings.append(
                f"{name} edge R2 is undefined"
            )

        elif edge["r2"] < 0.5:
            warnings.append(
                f"{name} edge has low R2"
            )

    status = (
        "INVALID_EDGES"
        if minimum_gap <= 0
        else "FIT_WARNING"
        if warnings
        else "SUCCESS"
    )

    return {
        **base_result,

        "status": status,

        "dry_edge": dry_edge,

        "wet_edge": wet_edge,

        "fitted_ndvi_min": fitted_min,

        "fitted_ndvi_max": fitted_max,

        "minimum_temperature_gap": (
            minimum_gap
        ),

        "warnings": warnings,

        "regression_lines": [
            {
                "ndvi": float(ndvi),
                "dry_lst": float(dry),
                "wet_lst": float(wet),
            }
            for ndvi, dry, wet in zip(
                grid,
                dry_grid,
                wet_grid,
            )
        ],
    }
