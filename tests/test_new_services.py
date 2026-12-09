
import json

from backend.services.gee_service import (
    initialize_gee,
)

from backend.services.chirps_service import (
    get_chirps_statistics,
)

from backend.services.modis_service import (
    get_modis_ndvi_statistics,
    get_modis_lst_statistics,
)

from backend.services.soil_moisture_service import (
    get_soil_moisture_statistics,
)


def run_test(name, function, start, end):
    print("\n" + "=" * 65)
    print("TEST:", name)
    print("PERIOD:", start, "->", end)

    try:
        result = function(start, end)

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False,
        ))

        assert result["status"] == "SUCCESS"

        print("TEST_RESULT: PASS")
        return True

    except Exception as error:
        print("TEST_RESULT: FAIL")
        print("ERROR:", str(error))
        return False


def main():
    initialize_gee()

    print("GEE_CONNECTION: OK")

    periods = [
        ("2010-06-01", "2010-07-01"),
        ("2025-06-01", "2025-07-01"),
    ]

    services = [
        ("CHIRPS", get_chirps_statistics),
        ("MODIS NDVI", get_modis_ndvi_statistics),
        ("MODIS LST", get_modis_lst_statistics),
        ("SOIL MOISTURE", get_soil_moisture_statistics),
    ]

    passed = 0
    total = 0

    for start, end in periods:
        for name, function in services:
            total += 1

            if run_test(
                name, function, start, end
            ):
                passed += 1

    print("\n" + "=" * 65)
    print("TOTAL_TESTS:", total)
    print("PASSED:", passed)
    print("FAILED:", total - passed)

    if passed == total:
        print("ALL_TESTS: SUCCESS")
    else:
        print("ALL_TESTS: FAILED")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
