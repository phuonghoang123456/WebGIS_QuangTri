
import json
import math

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.data_harmonization_service import (
    get_month_period,
    get_harmonization_statistics,
)


TEST_PERIODS = [
    (2010, 6),
    (2025, 6),
    (2020, 3),
    (2020, 9),
]


def validate_result(result):
    assert result["status"] in (
        "SUCCESS",
        "LOW_COVERAGE",
        "NO_VALID_PIXELS",
    )

    assert (
        900 <= result["scale_m"] <= 1100
    ), "Unexpected MODIS grid resolution"

    assert (
        result["temporal_resolution"]
        == "monthly"
    )

    assert (
        result["ndvi_candidate_image_count"] > 0
    )

    assert (
        result["lst_candidate_image_count"] > 0
    )

    assert result["total_area_km2"] > 0

    assert (
        0 <= result["joint_valid_area_percent"]
        <= 100.000001
    )

    assert (
        0 <= result["joint_valid_area_km2"]
        <= result["total_area_km2"] + 1e-6
    )

    assert result["missing_area_km2"] >= 0

    assert math.isclose(
        result["joint_valid_area_km2"]
        + result["missing_area_km2"],
        result["total_area_km2"],
        rel_tol=1e-6,
        abs_tol=1e-6,
    )

    if result["status"] != "NO_VALID_PIXELS":

        assert result["paired_pixel_count"] > 0

        ndvi = result["ndvi"]
        lst = result["lst"]

        assert ndvi["mean"] is not None
        assert lst["mean"] is not None

        assert -1 <= ndvi["mean"] <= 1

        assert (
            ndvi["min"]
            <= ndvi["mean"]
            <= ndvi["max"]
        )

        assert (
            lst["min"]
            <= lst["mean"]
            <= lst["max"]
        )

        assert ndvi["std_dev"] >= 0
        assert lst["std_dev"] >= 0

    else:
        assert result["paired_pixel_count"] == 0


def run_test(year, month):
    start_date, end_date = get_month_period(
        year,
        month,
    )

    print("\n" + "=" * 70)

    print(
        f"TEST: HARMONIZATION {month:02d}/{year}"
    )

    print("START_DATE:", start_date)
    print("END_DATE_EXCLUSIVE:", end_date)

    try:
        result = get_harmonization_statistics(
            start_date,
            end_date,
        )

        print(
            json.dumps(
                result,
                indent=4,
                ensure_ascii=False,
            )
        )

        validate_result(result)

        if result["status"] != "SUCCESS":
            print(
                "DATA_QUALITY_WARNING:",
                result["quality_warning"],
            )

        print("TEST_RESULT: PASS")

        return True

    except Exception as error:
        print("TEST_RESULT: FAIL")
        print("ERROR:", str(error))

        return False


def main():
    print("=" * 70)
    print("WEBGIS QUANG TRI")
    print("DATA HARMONIZATION AUTOMATED TEST")
    print("=" * 70)

    try:
        initialize_gee()
        print("GEE_CONNECTION: OK")

    except Exception as error:
        print("GEE_CONNECTION: FAILED")
        print("ERROR:", str(error))
        raise SystemExit(1)

    passed = 0

    for year, month in TEST_PERIODS:
        if run_test(year, month):
            passed += 1

    total = len(TEST_PERIODS)

    print("\n" + "=" * 70)

    print("TOTAL_TESTS:", total)
    print("PASSED:", passed)
    print("FAILED:", total - passed)

    print(
        "SUCCESS_RATE:",
        f"{passed / total * 100:.2f}%"
    )

    if passed == total:
        print("ALL_TESTS: SUCCESS")

    else:
        print("ALL_TESTS: FAILED")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
