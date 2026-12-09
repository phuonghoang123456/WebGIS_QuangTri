
import numpy as np

from backend.services.tvdi_regression_service import (
    fit_tvdi_edges,
)

from backend.services.tvdi_calculation_service import (
    calculate_pixel_tvdi,
    calculate_sample_statistics,
)


BIN_COUNTS = [10, 20, 30, 40]

PERCENTILE_PAIRS = [
    (2, 98),
    (5, 95),
    (10, 90),
]

BASELINE = (20, 5, 95)

ACCEPTED_STATUSES = (
    "SUCCESS",
    "FIT_WARNING",
)


def get_configurations():
    configurations = []

    index = 1

    for bin_count in BIN_COUNTS:

        for wet, dry in PERCENTILE_PAIRS:

            configurations.append({
                "config_id": f"C{index:02d}",
                "bin_count": bin_count,
                "wet_percentile": wet,
                "dry_percentile": dry,
                "is_baseline": (
                    (bin_count, wet, dry)
                    == BASELINE
                ),
            })

            index += 1

    return configurations


def compare_with_baseline(
    samples,
    regression,
    baseline_regression,
):
    if regression.get("status") not in ACCEPTED_STATUSES:
        return None

    if baseline_regression.get("status") not in ACCEPTED_STATUSES:
        return None

    current_values = []
    baseline_values = []

    for sample in samples:

        ndvi = float(sample["ndvi"])
        lst = float(sample["lst"])

        current = calculate_pixel_tvdi(
            ndvi,
            lst,
            regression,
        )

        baseline = calculate_pixel_tvdi(
            ndvi,
            lst,
            baseline_regression,
        )

        if current is None or baseline is None:
            continue

        current_values.append(
            current["tvdi"]
        )

        baseline_values.append(
            baseline["tvdi"]
        )

    count = len(current_values)

    if count == 0:
        return None

    current = np.asarray(
        current_values,
        dtype=float,
    )

    baseline = np.asarray(
        baseline_values,
        dtype=float,
    )

    differences = current - baseline

    correlation = None

    if (
        count >= 2
        and np.std(current) > 0
        and np.std(baseline) > 0
    ):
        correlation = float(
            np.corrcoef(
                current,
                baseline,
            )[0, 1]
        )

    return {
        "common_sample_count": count,

        "common_sample_percent": (
            count / len(samples) * 100
        ),

        "baseline_mean_tvdi": float(
            np.mean(baseline)
        ),

        "current_mean_tvdi": float(
            np.mean(current)
        ),

        "mean_difference": float(
            np.mean(differences)
        ),

        "mae_difference": float(
            np.mean(
                np.abs(differences)
            )
        ),

        "rmse_difference": float(
            np.sqrt(
                np.mean(differences ** 2)
            )
        ),

        "correlation": correlation,

        "severe_drought_agreement_percent": float(
            np.mean(
                (current >= 0.8)
                == (baseline >= 0.8)
            ) * 100
        ),
    }


def evaluate_configuration(
    samples,
    configuration,
    baseline_regression,
):
    regression = fit_tvdi_edges(
        samples,

        bin_count=configuration[
            "bin_count"
        ],

        wet_percentile=configuration[
            "wet_percentile"
        ],

        dry_percentile=configuration[
            "dry_percentile"
        ],
    )

    result = {
        **configuration,

        "status": regression["status"],

        "sample_count": regression.get(
            "sample_count"
        ),

        "valid_bin_count": regression.get(
            "valid_bin_count", 0
        ),

        "valid_bin_percent": (
            regression.get(
                "valid_bin_count", 0
            )
            / configuration["bin_count"]
            * 100
        ),

        "dry_slope": None,
        "wet_slope": None,

        "dry_r2": None,
        "wet_r2": None,

        "dry_rmse": None,
        "wet_rmse": None,

        "dry_mae": None,
        "wet_mae": None,

        "minimum_temperature_gap": None,

        "fitted_ndvi_min": None,
        "fitted_ndvi_max": None,

        "valid_tvdi_sample_count": 0,
        "valid_tvdi_sample_percent": None,

        "mean_tvdi": None,
        "std_tvdi": None,

        "clipped_sample_percent": None,

        "severe_drought_sample_percent": None,

        "common_sample_count": None,
        "common_sample_percent": None,

        "mean_difference": None,
        "mae_difference": None,
        "rmse_difference": None,

        "correlation": None,

        "severe_drought_agreement_percent": None,

        "warnings": regression.get(
            "warnings", []
        ),

        "regression": regression,
    }

    if regression["status"] not in ACCEPTED_STATUSES:
        return result

    dry = regression["dry_edge"]
    wet = regression["wet_edge"]

    statistics = calculate_sample_statistics(
        samples,
        regression,
    )

    valid_count = statistics.get(
        "valid_sample_count", 0
    )

    severe_percent = None

    for item in statistics.get(
        "classes", []
    ):

        if item["id"] == 5:
            severe_percent = item[
                "sample_percent"
            ]

    result.update({
        "dry_slope": dry["slope"],
        "wet_slope": wet["slope"],

        "dry_r2": dry["r2"],
        "wet_r2": wet["r2"],

        "dry_rmse": dry["rmse"],
        "wet_rmse": wet["rmse"],

        "dry_mae": dry["mae"],
        "wet_mae": wet["mae"],

        "minimum_temperature_gap": regression[
            "minimum_temperature_gap"
        ],

        "fitted_ndvi_min": regression[
            "fitted_ndvi_min"
        ],

        "fitted_ndvi_max": regression[
            "fitted_ndvi_max"
        ],

        "valid_tvdi_sample_count": valid_count,

        "valid_tvdi_sample_percent": (
            valid_count / len(samples) * 100
            if samples else None
        ),

        "mean_tvdi": statistics.get(
            "mean"
        ),

        "std_tvdi": statistics.get(
            "std_dev"
        ),

        "clipped_sample_percent": statistics.get(
            "clipped_sample_percent"
        ),

        "severe_drought_sample_percent": (
            severe_percent
        ),
    })

    comparison = compare_with_baseline(
        samples,
        regression,
        baseline_regression,
    )

    if comparison is not None:
        result.update(comparison)

    return result


def evaluate_sensitivity(samples):
    configurations = get_configurations()

    baseline_regression = fit_tvdi_edges(
        samples,
        bin_count=20,
        wet_percentile=5,
        dry_percentile=95,
    )

    results = []

    for configuration in configurations:

        result = evaluate_configuration(
            samples,
            configuration,
            baseline_regression,
        )

        results.append(result)

    return {
        "sample_count": len(samples),

        "configuration_count": len(
            configurations
        ),

        "baseline_config": "C05",

        "baseline_status": baseline_regression[
            "status"
        ],

        "successful_configurations": sum(
            row["status"] == "SUCCESS"
            for row in results
        ),

        "warning_configurations": sum(
            row["status"] == "FIT_WARNING"
            for row in results
        ),

        "unusable_configurations": sum(
            row["status"] not in ACCEPTED_STATUSES
            for row in results
        ),

        "results": results,
    }
