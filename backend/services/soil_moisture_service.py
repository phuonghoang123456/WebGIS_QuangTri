
import ee

from backend.services.gee_service import (
    initialize_gee,
    get_quangtri_geometry,
)

COLLECTION = "ECMWF/ERA5_LAND/MONTHLY_AGGR"
BAND = "volumetric_soil_water_layer_1"
SCALE = 11132


def get_soil_moisture_statistics(
    start_date, end_date
):
    initialize_gee()

    geometry = get_quangtri_geometry()

    collection = (
        ee.ImageCollection(COLLECTION)
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .select(BAND)
    )

    count = collection.size().getInfo()

    result = {
        "source": "ERA5-Land",
        "depth_cm": "0-7",
        "unit": "m3/m3",
        "scale_m": SCALE,
        "image_count": count,
        "start_date": start_date,
        "end_date_exclusive": end_date,
        "mean": None,
        "mean_percent": None,
        "status": "NO_DATA",
    }

    if count == 0:
        return result

    image = collection.mean().rename(
        "soil_moisture"
    )

    stats = image.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=geometry,
        scale=SCALE,
        maxPixels=1e9,
        tileScale=4,
    ).getInfo()

    value = stats.get("soil_moisture")

    if value is None:
        result["status"] = "NO_VALID_PIXELS"
        return result

    result["mean"] = value
    result["mean_percent"] = value * 100
    result["status"] = "SUCCESS"

    return result
