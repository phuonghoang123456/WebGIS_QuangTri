
import json
import requests
from getpass import getpass

BASE_URL = "http://127.0.0.1:5000"

SESSION = requests.Session()

PERIOD = {
    "start_date": "2010-06-01",
    "end_date": "2010-06-30",
}

TESTS = [
    (
        "DATA SOURCES",
        "/api/research/sources",
        {},
        200,
    ),
    (
        "CHIRPS",
        "/api/research/chirps/statistics",
        PERIOD,
        200,
    ),
    (
        "MODIS NDVI",
        "/api/research/modis/ndvi",
        PERIOD,
        200,
    ),
    (
        "MODIS LST",
        "/api/research/modis/lst",
        PERIOD,
        200,
    ),
    (
        "SOIL MOISTURE",
        "/api/research/soil-moisture",
        PERIOD,
        200,
    ),
    (
        "RESEARCH SUMMARY",
        "/api/research/summary",
        PERIOD,
        200,
    ),
    (
        "CHIRPS MONTHLY",
        "/api/research/chirps/monthly",
        {"year": 2010},
        200,
    ),
    (
        "INVALID YEAR",
        "/api/research/chirps/statistics",
        {"year": 2005},
        400,
    ),
    (
        "INVALID DATE RANGE",
        "/api/research/modis/ndvi",
        {
            "start_date": "2025-07-01",
            "end_date": "2025-06-01",
        },
        400,
    ),
    (
        "MISSING END DATE",
        "/api/research/modis/lst",
        {"start_date": "2025-06-01"},
        400,
    ),
    (
        "PARTIAL SOIL MOISTURE MONTH",
        "/api/research/soil-moisture",
        {
            "start_date": "2025-06-10",
            "end_date": "2025-06-20",
        },
        400,
    ),
]


# ==========================================
# LOGIN AND JWT AUTHENTICATION
# ==========================================

def login():
    print("\n" + "=" * 65)
    print("WEBGIS ACCOUNT LOGIN")
    print("=" * 65)

    email = input("Email: ").strip()
    password = getpass("Password: ")

    try:
        response = SESSION.post(
            BASE_URL + "/api/auth/login",
            json={
                "email": email,
                "password": password,
            },
            timeout=30,
        )

        print("LOGIN_HTTP:", response.status_code)

        data = response.json()

        if response.status_code != 200:
            print("LOGIN_STATUS: FAILED")
            print("MESSAGE:", data.get("message"))
            return False

        token = data.get("access_token")

        if not token:
            print("LOGIN_STATUS: FAILED")
            print("ERROR: Access token not found")
            return False

        SESSION.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        })

        user = data.get("user", {})

        print("LOGIN_STATUS: SUCCESS")
        print("USERNAME:", user.get("username"))
        print("ROLE:", user.get("role"))
        print("JWT_TOKEN: RECEIVED")

        return True

    except Exception as error:
        print("LOGIN_STATUS: FAILED")
        print("ERROR:", str(error))
        return False


# ==========================================
# VERIFY AUTHENTICATION
# ==========================================

def verify_authentication():
    print("\n" + "=" * 65)
    print("VERIFY AUTHENTICATION")

    try:
        response = SESSION.get(
            BASE_URL + "/api/auth/me",
            timeout=30,
        )

        print("AUTH_HTTP:", response.status_code)

        if response.status_code == 200:
            print("AUTH_STATUS: SUCCESS")
            return True

        print("AUTH_STATUS: FAILED")
        print(response.text)
        return False

    except Exception as error:
        print("AUTH_STATUS: FAILED")
        print("ERROR:", str(error))
        return False


# ==========================================
# TEST API WITHOUT AUTHENTICATION
# ==========================================

def test_unauthorized():
    print("\n" + "=" * 65)
    print("TEST: UNAUTHORIZED ACCESS")

    try:
        response = requests.get(
            BASE_URL + "/api/research/sources",
            timeout=30,
        )

        print("EXPECTED_HTTP: 401")
        print("ACTUAL_HTTP:", response.status_code)

        assert response.status_code == 401, (
            "API must reject unauthenticated requests"
        )

        print("TEST_RESULT: PASS")
        return True

    except Exception as error:
        print("TEST_RESULT: FAIL")
        print("ERROR:", str(error))
        return False


# ==========================================
# RUN API TEST
# ==========================================

def run_test(name, path, params, expected):
    print("\n" + "=" * 65)
    print("TEST:", name)

    try:
        response = SESSION.get(
            BASE_URL + path,
            params=params,
            timeout=300,
        )

        print("URL:", response.url)
        print("EXPECTED_HTTP:", expected)
        print("ACTUAL_HTTP:", response.status_code)

        data = response.json()

        print(json.dumps(
            data,
            indent=4,
            ensure_ascii=False,
        ))

        assert response.status_code == expected, (
            f"Expected HTTP {expected}, "
            f"received {response.status_code}"
        )

        if expected == 200:

            assert data.get("status") == "SUCCESS", (
                f"Unexpected status: {data.get('status')}"
            )

            if name == "DATA SOURCES":
                assert len(data["sources"]) == 4

            elif name == "CHIRPS MONTHLY":
                assert len(data["data"]) == 12

            elif name == "RESEARCH SUMMARY":
                assert len(data["data"]) == 4

            elif name == "CHIRPS":
                assert data["image_count"] == 30
                assert data["total_rainfall_mm"] >= 0

            elif name == "MODIS NDVI":
                assert -1 <= data["mean"] <= 1

            elif name == "MODIS LST":
                assert data["mean"] is not None

            elif name == "SOIL MOISTURE":
                assert 0 <= data["mean"] <= 1

        else:
            assert data.get("status") == "ERROR"

        print("TEST_RESULT: PASS")
        return True

    except Exception as error:
        print("TEST_RESULT: FAIL")
        print("ERROR:", str(error))
        return False


# ==========================================
# MAIN
# ==========================================

def main():
    print("=" * 65)
    print("WEBGIS QUANG TRI")
    print("RESEARCH API AUTOMATED TEST")
    print("=" * 65)

    if not login():
        print("\nSTOP: LOGIN FAILED")
        raise SystemExit(1)

    if not verify_authentication():
        print("\nSTOP: AUTHENTICATION FAILED")
        raise SystemExit(1)

    passed = 0

    if test_unauthorized():
        passed += 1

    for test in TESTS:
        if run_test(*test):
            passed += 1

    total = len(TESTS) + 1

    print("\n" + "=" * 65)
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
