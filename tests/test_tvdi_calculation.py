
import json
import math

from pathlib import Path

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.tvdi_calculation_service import (
    calculate_pixel_tvdi,
    classify_tvdi,
    analyze_monthly_tvdi,
)


ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = ROOT / "data" / "tvdi"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


SYNTHETIC_REGRESSION = {
    "status": "SUCCESS",

    "fitted_ndvi_min": 0.1,
    "fitted_ndvi_max": 1.0,

    "dry_edge": {
        "intercept": 40.0,
        "slope": 0.0,
    },

    "wet_edge": {
        "intercept": 20.0,
        "slope": 0.0,
    },
}


def test_tvdi_formula():
    result = calculate_pixel_tvdi(
        0.5,
        30.0,
        SYNTHETIC_REGRESSION,
    )

    assert math.isclose(
        result["tvdi"],
        0.5,
        abs_tol=1e-8,
    )


def test_wet_edge():
    result = calculate_pixel_tvdi(
        0.5,
        20.0,
        SYNTHETIC_REGRESSION,
    )

    assert result["tvdi"] == 0


def test_dry_edge():
    result = calculate_pixel_tvdi(
        0.5,
        40.0,
        SYNTHETIC_REGRESSION,
    )

    assert result["tvdi"] == 1


def test_clipping():
    low = calculate_pixel_tvdi(
        0.5,
        15.0,
        SYNTHETIC_REGRESSION,
    )

    high = calculate_pixel_tvdi(
        0.5,
        45.0,
        SYNTHETIC_REGRESSION,
    )

    assert low["tvdi"] == 0
    assert high["tvdi"] == 1

    assert low["was_clipped"]
    assert high["was_clipped"]

    assert low["raw_tvdi"] < 0
    assert high["raw_tvdi"] > 1


def test_invalid_gap():
    regression = {
        **SYNTHETIC_REGRESSION,

        "dry_edge": {
            "intercept": 20.0,
            "slope": 0.0,
        },
    }

    result = calculate_pixel_tvdi(
        0.5,
        20.0,
        regression,
    )

    assert result is None


def test_outside_ndvi():
    result = calculate_pixel_tvdi(
        0.05,
        30.0,
        SYNTHETIC_REGRESSION,
    )

    assert result is None


def test_classification():
    cases = [
        (0.0, 1),
        (0.1, 1),
        (0.2, 2),
        (0.4, 3),
        (0.6, 4),
        (0.8, 5),
        (1.0, 5),
        (-0.1, None),
        (1.1, None),
        (None, None),
    ]

    for value, expected in cases:
        assert classify_tvdi(value) == expected


def test_real_period(year, month):
    result = analyze_monthly_tvdi(
        year,
        month,
    )

    print("STATUS:", result["status"])

    print(
        "WARNINGS:",
        result["warnings"],
    )

    spatial = result.get(
        "spatial_statistics"
    )

    if spatial is not None:

        print(
            "TVDI_COVERAGE:",
            spatial["coverage_percent"],
        )

        print(
            "TVDI_MEAN:",
            spatial["mean"],
        )

        print(
            "TVDI_MIN:",
            spatial["min"],
        )

        print(
            "TVDI_MAX:",
            spatial["max"],
        )

        print(
            "VALID_AREA_KM2:",
            spatial["valid_area_km2"],
        )

        print(
            "MISSING_AREA_KM2:",
            spatial["missing_area_km2"],
        )

        print(
            "CLIPPED_AREA_PERCENT:",
            spatial.get(
                "clipped_area_percent"
            ),
        )

        assert (
            0 <= spatial["coverage_percent"]
            <= 100.000001
        )

        if spatial["valid_area_km2"] > 0:

            assert (
                0 <= spatial["min"]
                <= spatial["mean"]
                <= spatial["max"]
                <= 1
            )

            total_class_area = sum(
                row["area_km2"]
                for row in spatial["classes"]
            )

            assert math.isclose(
                total_class_area,
                spatial["valid_area_km2"],
                rel_tol=1e-5,
                abs_tol=0.01,
            )

            total_percent = sum(
                row["percent_valid_area"]
                for row in spatial["classes"]
            )

            assert math.isclose(
                total_percent,
                100,
                abs_tol=0.01,
            )

            for row in spatial["classes"]:
                print(
                    "CLASS:",
                    row["name"],
                    "| AREA:",
                    f'{row["area_km2"]:.2f}',
                    "km2 | PERCENT:",
                    f'{row["percent_valid_area"]:.2f}%',
                )

    if (year, month) == (2022, 10):

        assert result["status"] == (
            "NO_VALID_PIXELS"
        )

        assert spatial is None

    elif (year, month) == (2010, 11):

        assert result["status"] == (
            "INSUFFICIENT_SAMPLES"
        )

        assert spatial is None

    elif (year, month) in (
        (2010, 7),
        (2010, 6),
        (2025, 6),
    ):
        assert spatial is not None

        assert spatial["valid_area_km2"] > 0

    output_file = OUTPUT_DIR / (
        f"tvdi_analysis_{year}_{month:02d}.json"
    )

    with output_file.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=4,
            allow_nan=False,
        )

    print("RESULT_FILE:", output_file)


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
    print("TVDI CALCULATION TEST")
    print("=" * 70)

    initialize_gee()

    print("GEE_CONNECTION: OK")

    tests = [
        ("TVDI FORMULA", test_tvdi_formula),
        ("WET EDGE", test_wet_edge),
        ("DRY EDGE", test_dry_edge),
        ("CLIPPING", test_clipping),
        ("INVALID GAP", test_invalid_gap),
        ("OUTSIDE NDVI", test_outside_ndvi),
        ("CLASSIFICATION", test_classification),
    ]

    periods = [
        (2010, 2),
        (2010, 7),
        (2010, 6),
        (2010, 11),
        (2022, 10),
        (2025, 6),
    ]

    for year, month in periods:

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
