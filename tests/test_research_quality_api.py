
import json
import getpass

import requests


BASE_URL = "http://127.0.0.1:5000"

PREFIX = "/api/research/quality"

SESSION = requests.Session()

TIMEOUT = 300

PERIOD = {
    "start_date": "2010-06-01",
    "end_date": "2010-06-30",
}


def login():
    email = input("EMAIL: ").strip()

    password = getpass.getpass(
        "PASSWORD: "
    )

    response = SESSION.post(
        BASE_URL + "/api/auth/login",
        json={
            "email": email,
            "password": password,
        },
        timeout=30,
    )

    print("LOGIN_HTTP_STATUS:", response.status_code)

    response.raise_for_status()

    data = response.json()

    token = data.get("access_token")

    if not token:
        raise RuntimeError(
            "Access token not found"
        )

    SESSION.headers.update({
        "Authorization": f"Bearer {token}"
    })

    response = SESSION.get(
        BASE_URL + "/api/auth/me",
        timeout=30,
    )

    response.raise_for_status()

    print("AUTHENTICATION: OK")


def validate_ndvi(data):
    assert data["status"] == "SUCCESS"

    assert data["raw_image_count"] > 0

    assert (
        0 <= data["valid_pixel_ratio_percent"]
        <= 100.000001
    )


def validate_lst(data):
    validate_ndvi(data)


def validate_harmonization(data):
    assert data["status"] in (
        "SUCCESS",
        "LOW_COVERAGE",
        "NO_VALID_PIXELS",
    )

    assert (
        900 <= data["scale_m"] <= 1100
    )

    assert (
        0 <= data["joint_valid_area_percent"]
        <= 100.000001
    )


def validate_completeness(data):
    assert data["status"] == "SUCCESS"

    assert data["count"] == 192

    assert len(data["data"]) == 192

    periods = {
        row["period"]
        for row in data["data"]
    }

    assert len(periods) == 192

    assert "2010-01" in periods

    assert "2025-12" in periods


def validate_summary(data):
    assert data["status"] == "SUCCESS"

    summary = data["summary"]

    assert summary["expected_months"] == 192

    assert summary["evaluated_months"] == 192

    assert summary["error_months"] == 0

    assert (
        summary["successful_months"]
        + summary["low_coverage_months"]
        + summary["no_valid_pixel_months"]
        == 192
    )

    assert len(
        data["yearly_statistics"]
    ) == 16


def validate_one_year(data):
    assert data["count"] == 12

    assert all(
        row["year"] == 2010
        for row in data["data"]
    )


def validate_missing_month(data):
    assert data["count"] == 12

    october = next(
        row for row in data["data"]
        if row["period"] == "2022-10"
    )

    assert (
        october["status"]
        == "NO_VALID_PIXELS"
    )

    assert october["paired_pixel_count"] == 0

    assert october["coverage_percent"] == 0


def validate_error(data):
    assert data["status"] == "ERROR"


def run_test(
    name,
    endpoint,
    params=None,
    expected_status=200,
    validator=None,
    download=False,
    authenticated=True,
):
    print("\n" + "=" * 70)
    print("TEST:", name)

    try:
        client = (
            SESSION
            if authenticated
            else requests
        )

        response = client.get(
            BASE_URL + PREFIX + endpoint,
            params=params,
            timeout=TIMEOUT,
        )

        print(
            "HTTP_STATUS:",
            response.status_code,
        )

        assert (
            response.status_code
            == expected_status
        ), response.text[:500]

        if download:
            assert "text/csv" in (
                response.headers.get(
                    "Content-Type",
                    "",
                )
            )

            assert len(response.content) > 0

            print(
                "CSV_BYTES:",
                len(response.content),
            )

        else:
            data = response.json()

            if validator:
                validator(data)

            preview = json.dumps(
                data,
                ensure_ascii=False,
                indent=2,
            )

            print(preview[:1500])

        print("TEST_RESULT: PASS")

        return True

    except Exception as error:
        print("TEST_RESULT: FAIL")
        print("ERROR:", repr(error))

        return False


def main():
    print("=" * 70)
    print("WEBGIS QUANG TRI")
    print("RESEARCH QUALITY API TEST")
    print("=" * 70)

    login()

    tests = [
        {
            "name": "UNAUTHORIZED ACCESS",
            "endpoint": "/summary",
            "expected_status": 401,
            "authenticated": False,
        },
        {
            "name": "NDVI QUALITY",
            "endpoint": "/ndvi",
            "params": PERIOD,
            "validator": validate_ndvi,
        },
        {
            "name": "LST QUALITY",
            "endpoint": "/lst",
            "params": PERIOD,
            "validator": validate_lst,
        },
        {
            "name": "HARMONIZATION",
            "endpoint": "/harmonization",
            "params": PERIOD,
            "validator": validate_harmonization,
        },
        {
            "name": "COMPLETENESS 192 MONTHS",
            "endpoint": "/completeness",
            "validator": validate_completeness,
        },
        {
            "name": "QUALITY SUMMARY",
            "endpoint": "/summary",
            "validator": validate_summary,
        },
        {
            "name": "FILTER YEAR 2010",
            "endpoint": "/completeness",
            "params": {
                "start_year": 2010,
                "end_year": 2010,
            },
            "validator": validate_one_year,
        },
        {
            "name": "MISSING DATA OCTOBER 2022",
            "endpoint": "/completeness",
            "params": {
                "start_year": 2022,
                "end_year": 2022,
            },
            "validator": validate_missing_month,
        },
        {
            "name": "INVALID YEAR",
            "endpoint": "/summary",
            "params": {
                "start_year": 2005,
                "end_year": 2025,
            },
            "expected_status": 400,
            "validator": validate_error,
        },
        {
            "name": "REVERSED YEAR RANGE",
            "endpoint": "/completeness",
            "params": {
                "start_year": 2025,
                "end_year": 2010,
            },
            "expected_status": 400,
            "validator": validate_error,
        },
        {
            "name": "INVALID MONTH PERIOD",
            "endpoint": "/harmonization",
            "params": {
                "start_date": "2010-06-05",
                "end_date": "2010-06-20",
            },
            "expected_status": 400,
            "validator": validate_error,
        },
        {
            "name": "DOWNLOAD CSV",
            "endpoint": "/download",
            "download": True,
        },
    ]

    passed = 0

    for test in tests:
        if run_test(**test):
            passed += 1

    total = len(tests)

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
    try:
        main()

    finally:
        SESSION.close()
