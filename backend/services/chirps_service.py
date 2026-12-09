
import ee

from backend.services.gee_service import (
    initialize_gee,
    get_quangtri_geometry,
)

CHIRPS_COLLECTION = "UCSB-CHG/CHIRPS/DAILY"
CHIRPS_SCALE = 5566


def get_chirps_collection(start_date, end_date):
    initialize_gee()

    geometry = get_quangtri_geometry()

    return (
        ee.ImageCollection(CHIRPS_COLLECTION)
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .select("precipitation")
    )


def get_chirps_statistics(start_date, end_date):
    geometry = get_quangtri_geometry()

    collection = get_chirps_collection(
        start_date, end_date
    )

    image_count = collection.size().getInfo()

    expected_days = int(
        ee.Date(end_date)
        .difference(ee.Date(start_date), "day")
        .getInfo()
    )

    result = {
        "source": "CHIRPS",
        "start_date": start_date,
        "end_date_exclusive": end_date,
        "scale_m": CHIRPS_SCALE,
        "image_count": image_count,
        "expected_days": expected_days,
        "total_rainfall_mm": None,
        "average_daily_rainfall_mm": None,
        "status": "NO_DATA",
    }

    if image_count == 0:
        return result

    total = collection.sum().rename(
        "total_rainfall_mm"
    )

    daily = collection.mean().rename(
        "average_daily_rainfall_mm"
    )

    stats = total.addBands(daily).reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=geometry,
        scale=CHIRPS_SCALE,
        maxPixels=1e9,
        tileScale=4,
    ).getInfo()

    result.update(stats)

    if result["total_rainfall_mm"] is None:
        result["status"] = "NO_VALID_PIXELS"
    elif image_count != expected_days:
        result["status"] = "INCOMPLETE"
    else:
        result["status"] = "SUCCESS"

    return result


def get_chirps_monthly(year):
    year = int(year)

    if not 2010 <= year <= 2025:
        raise ValueError("Year must be 2010-2025")

    results = []

    for month in range(1, 13):
        start = f"{year}-{month:02d}-01"

        if month == 12:
            end = f"{year + 1}-01-01"
        else:
            end = f"{year}-{month + 1:02d}-01"

        result = get_chirps_statistics(start, end)
        result["year"] = year
        result["month"] = month

        results.append(result)

    return results
