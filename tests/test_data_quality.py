
import json
import math

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.data_quality_service import (
    get_ndvi_quality,
    get_lst_quality,
)


TESTS = [
    (
        "NDVI JUNE 2010",
        get_ndvi_quality,
        "2010-06-01",
        "2010-07-01",
    ),
    (
        "LST JUNE 2010",
        get_lst_quality,
        "2010-06-01",
        "2010-07-01",
    ),
    (
        "NDVI JUNE 2025",
        get_ndvi_quality,
        "2025-06-01",
        "2025-07-01",
    ),
    (
        "LST JUNE 2025",
        get_lst_quality,
        "2025-06-01",
        "2025-07-01",
    ),
]


def validate_result(result):
    assert result["status"] == "SUCCESS", (
        f"Unexpected status: {result['status']}"
    )

    assert result["raw_image_count"] > 0

    assert (
        0 < result["valid_image_count"]
        <= result["raw_image_count"]
    )

    assert (
        result["valid_image_count"]
        + result["removed_image_count"]
        == result["raw_image_count"]
    )

    assert result["total_pixels"] > 0

    assert (
        0 <= result["valid_pixels"]
        <= result["total_pixels"] + 1e-6
    )

    assert (
        0 <= result["valid_pixel_ratio_percent"]
        <= 100 + 1e-6
    )

    assert result["total_area_km2"] > 0

    assert (
        0 <= result["valid_area_km2"]
        <= result["total_area_km2"] + 1e-6
    )

    assert result["missing_area_km2"] >= 0

    assert math.isclose(
        result["valid_area_km2"]
        + result["missing_area_km2"],
        result["total_area_km2"],
        rel_tol=1e-6,
        abs_tol=1e-6,
    )

    assert (
        0 <= result["valid_area_ratio_percent"]
        <= 100 + 1e-6
    )

    assert (
        0 <= result["valid_observation_ratio_percent"]
        <= 100 + 1e-6
    )


def run_test(
    name,
    function,
    start_date,
    end_date,
):
    print("\n" + "=" * 70)
    print("TEST:", name)
    print("START_DATE:", start_date)
    print("END_DATE_EXCLUSIVE:", end_date)

    try:
        result = function(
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

        print("TEST_RESULT: PASS")
        return True

    except Exception as error:
        print("TEST_RESULT: FAIL")
        print("ERROR:", str(error))
        return False


def main():
    print("=" * 70)
    print("WEBGIS QUANG TRI")
    print("DATA QUALITY AUTOMATED TEST")
    print("=" * 70)

    try:
        initialize_gee()
        print("GEE_CONNECTION: OK")

    except Exception as error:
        print("GEE_CONNECTION: FAILED")
        print("ERROR:", str(error))
        raise SystemExit(1)

    passed = 0

    for test in TESTS:
        if run_test(*test):
            passed += 1

    total = len(TESTS)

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
