
import csv
import json
import math

from pathlib import Path

import numpy as np

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.tvdi_sampling_service import (
    extract_ndvi_lst_samples,
)

from backend.services.tvdi_regression_service import (
    fit_linear_edge,
    fit_tvdi_edges,
)


ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = ROOT / "data" / "tvdi"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


TEST_PERIODS = [
    (2010, 2),
    (2010, 7),
    (2010, 6),
    (2010, 11),
    (2022, 10),
    (2025, 6),
]


def test_linear_regression():
    x = [
        0.2,
        0.3,
        0.4,
        0.5,
        0.6,
        0.7,
    ]

    y = [
        45 - 15 * value
        for value in x
    ]

    result = fit_linear_edge(x, y)

    assert math.isclose(
        result["intercept"],
        45,
        abs_tol=1e-8,
    )

    assert math.isclose(
        result["slope"],
        -15,
        abs_tol=1e-8,
    )

    assert math.isclose(
        result["r2"],
        1,
        abs_tol=1e-8,
    )

    assert result["rmse"] < 1e-8


def test_synthetic_edges():
    samples = []

    for ndvi in np.linspace(
        0.12,
        0.98,
        20,
    ):
        dry = 45 - 15 * ndvi
        wet = 25 - 2 * ndvi

        for lst in np.linspace(
            wet,
            dry,
            100,
        ):
            samples.append({
                "ndvi": float(ndvi),
                "lst": float(lst),
            })

    result = fit_tvdi_edges(
        samples,
        bin_count=20,
        wet_percentile=5,
        dry_percentile=95,
    )

    assert result["status"] == "SUCCESS"

    assert result["valid_bin_count"] >= 6

    assert result["dry_edge"]["slope"] < 0

    assert result["minimum_temperature_gap"] > 0

    assert result["dry_edge"]["r2"] > 0.99

    assert result["wet_edge"]["r2"] > 0.99


def test_empty_samples():
    result = fit_tvdi_edges([])

    assert result["status"] == (
        "NO_VALID_PIXELS"
    )

    assert result["dry_edge"] is None

    assert result["wet_edge"] is None


def test_insufficient_bins():
    samples = [
        {
            "ndvi": 0.5,
            "lst": 30.0,
        }
        for _ in range(100)
    ]

    result = fit_tvdi_edges(samples)

    assert result["status"] == (
        "INSUFFICIENT_BINS"
    )


def save_results(
    year,
    month,
    sampling,
    regression,
):
    period = f"{year}_{month:02d}"

    sample_file = OUTPUT_DIR / (
        f"ndvi_lst_samples_{period}.csv"
    )

    result_file = OUTPUT_DIR / (
        f"tvdi_regression_{period}.json"
    )

    with sample_file.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "ndvi",
                "lst",
            ],
        )

        writer.writeheader()

        writer.writerows(
            sampling["samples"]
        )

    metadata = {
        key: value
        for key, value in sampling.items()
        if key != "samples"
    }

    with result_file.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            {
                "sampling": metadata,
                "regression": regression,
            },
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        )

    print("SAMPLE_FILE:", sample_file)
    print("RESULT_FILE:", result_file)


def test_real_period(year, month):
    sampling = extract_ndvi_lst_samples(
        year,
        month,
    )

    assert sampling["status"] in (
        "SUCCESS",
        "LOW_COVERAGE",
        "INSUFFICIENT_SAMPLES",
        "NO_VALID_PIXELS",
    )

    assert (
        900 <= sampling["scale_m"] <= 1100
    )

    assert (
        0 <= sampling["joint_coverage_percent"]
        <= 100.000001
    )

    assert (
        sampling["sample_count"]
        == len(sampling["samples"])
    )

    assert (
        sampling["sample_count"]
        <= sampling["maximum_samples"]
    )

    print(
        "SAMPLING_STATUS:",
        sampling["status"],
    )

    print(
        "JOINT_COVERAGE:",
        f'{sampling["joint_coverage_percent"]:.2f}%',
    )

    print(
        "ELIGIBLE_COVERAGE:",
        f'{sampling["eligible_coverage_percent"]:.2f}%',
    )

    print(
        "SAMPLE_COUNT:",
        sampling["sample_count"],
    )

    print(
        "SCALE_M:",
        sampling["scale_m"],
    )

    if sampling["status"] in (
        "NO_VALID_PIXELS",
        "INSUFFICIENT_SAMPLES",
    ):
        regression = {
            "status": "SKIPPED",
            "reason": sampling["status"],
            "dry_edge": None,
            "wet_edge": None,
        }

    else:
        regression = fit_tvdi_edges(
            sampling["samples"],
            bin_count=20,
            wet_percentile=5,
            dry_percentile=95,
        )

        assert regression["status"] in (
            "SUCCESS",
            "FIT_WARNING",
            "INVALID_EDGES",
            "INSUFFICIENT_BINS",
        )

        assert sum(
            row["sample_count"]
            for row in regression["bins"]
        ) == regression["sample_count"]

        print(
            "VALID_BINS:",
            regression["valid_bin_count"],
        )

        if regression["dry_edge"]:
            dry = regression["dry_edge"]
            wet = regression["wet_edge"]

            print(
                "DRY_EDGE:",
                f'{dry["intercept"]:.4f} '
                f'+ ({dry["slope"]:.4f}) * NDVI',
            )

            print(
                "WET_EDGE:",
                f'{wet["intercept"]:.4f} '
                f'+ ({wet["slope"]:.4f}) * NDVI',
            )

            print("DRY_R2:", dry["r2"])
            print("WET_R2:", wet["r2"])

            print("DRY_RMSE:", dry["rmse"])
            print("WET_RMSE:", wet["rmse"])

            print(
                "MINIMUM_TEMPERATURE_GAP:",
                regression[
                    "minimum_temperature_gap"
                ],
            )

            assert math.isfinite(
                dry["slope"]
            )

            assert math.isfinite(
                wet["slope"]
            )

            assert dry["rmse"] >= 0
            assert wet["rmse"] >= 0

    print(
        "REGRESSION_STATUS:",
        regression["status"],
    )

    print(
        "SAMPLING_WARNINGS:",
        sampling["warnings"],
    )

    print(
        "REGRESSION_WARNINGS:",
        regression.get("warnings", []),
    )

    if year == 2022 and month == 10:
        assert sampling["status"] == (
            "NO_VALID_PIXELS"
        )

        assert sampling["sample_count"] == 0

    save_results(
        year,
        month,
        sampling,
        regression,
    )


def run_test(name, function):
    print("\n" + "=" * 70)
    print("TEST:", name)

    try:
        function()

        print("TEST_RESULT: PASS")

        return True

    except Exception as error:
        print("TEST_RESULT: FAIL")
        print("ERROR:", repr(error))

        return False


def main():
    print("=" * 70)
    print("WEBGIS QUANG TRI")
    print("TVDI SAMPLING AND REGRESSION TEST")
    print("=" * 70)

    initialize_gee()

    print("GEE_CONNECTION: OK")

    tests = [
        (
            "LINEAR REGRESSION",
            test_linear_regression,
        ),
        (
            "SYNTHETIC EDGES",
            test_synthetic_edges,
        ),
        (
            "EMPTY SAMPLES",
            test_empty_samples,
        ),
        (
            "INSUFFICIENT BINS",
            test_insufficient_bins,
        ),
    ]

    for year, month in TEST_PERIODS:
        tests.append((
            f"REAL DATA {month:02d}/{year}",
            lambda y=year, m=month:
                test_real_period(y, m),
        ))

    passed = 0

    for name, function in tests:
        if run_test(name, function):
            passed += 1

    total = len(tests)

    print("\n" + "=" * 70)

    print("TOTAL_TESTS:", total)

    print("PASSED:", passed)

    print("FAILED:", total - passed)

    print(
        "SUCCESS_RATE:",
        f"{passed / total * 100:.2f}%",
    )

    if passed == total:
        print("ALL_TESTS: SUCCESS")

    else:
        print("ALL_TESTS: FAILED")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
