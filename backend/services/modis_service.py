
import ee

from backend.services.gee_service import (
    initialize_gee,
    get_quangtri_geometry,
)

NDVI_COLLECTION = "MODIS/061/MOD13Q1"
LST_COLLECTION = "MODIS/061/MOD11A2"

NDVI_SCALE = 250
LST_SCALE = 1000


def prepare_ndvi(image):
    qa = image.select("SummaryQA")

    raw = image.select("NDVI")

    mask = (
        qa.eq(0)
        .And(raw.gte(-2000))
        .And(raw.lte(10000))
    )

    ndvi = (
        raw.multiply(0.0001)
        .updateMask(mask)
        .rename("NDVI")
    )

    return ndvi.copyProperties(
        image, ["system:time_start"]
    )


def prepare_lst(image):
    qa = image.select("QC_Day")

    mandatory_qa = qa.bitwiseAnd(3)

    data_quality = (
        qa.rightShift(2).bitwiseAnd(3)
    )

    lst_error = (
        qa.rightShift(6).bitwiseAnd(3)
    )

    raw = image.select("LST_Day_1km")

    mask = (
        mandatory_qa.eq(0)
        .And(data_quality.eq(0))
        .And(lst_error.lte(1))
        .And(raw.gt(0))
    )

    lst = (
        raw.multiply(0.02)
        .subtract(273.15)
        .updateMask(mask)
        .rename("LST")
    )

    return lst.copyProperties(
        image, ["system:time_start"]
    )


def get_modis_ndvi_collection(
    start_date, end_date
):
    initialize_gee()

    geometry = get_quangtri_geometry()

    return (
        ee.ImageCollection(NDVI_COLLECTION)
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .map(prepare_ndvi)
    )


def get_modis_lst_collection(
    start_date, end_date
):
    initialize_gee()

    geometry = get_quangtri_geometry()

    return (
        ee.ImageCollection(LST_COLLECTION)
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
        .map(prepare_lst)
    )


def calculate_statistics(
    collection, band, scale
):
    geometry = get_quangtri_geometry()

    count = collection.size().getInfo()

    result = {
        "image_count": count,
        "scale_m": scale,
        "mean": None,
        "min": None,
        "max": None,
        "std_dev": None,
        "status": "NO_DATA",
    }

    if count == 0:
        return result

    image = collection.mean().rename(band)

    reducer = (
        ee.Reducer.mean()
        .combine(
            ee.Reducer.minMax(),
            sharedInputs=True,
        )
        .combine(
            ee.Reducer.stdDev(),
            sharedInputs=True,
        )
    )

    stats = image.reduceRegion(
        reducer=reducer,
        geometry=geometry,
        scale=scale,
        maxPixels=1e9,
        tileScale=4,
    ).getInfo()

    result.update({
        "mean": stats.get(f"{band}_mean"),
        "min": stats.get(f"{band}_min"),
        "max": stats.get(f"{band}_max"),
        "std_dev": stats.get(
            f"{band}_stdDev"
        ),
    })

    if result["mean"] is None:
        result["status"] = "NO_VALID_PIXELS"
    else:
        result["status"] = "SUCCESS"

    return result


def get_modis_ndvi_statistics(
    start_date, end_date
):
    collection = get_modis_ndvi_collection(
        start_date, end_date
    )

    result = calculate_statistics(
        collection, "NDVI", NDVI_SCALE
    )

    result.update({
        "source": "MODIS MOD13Q1",
        "unit": "dimensionless",
        "start_date": start_date,
        "end_date_exclusive": end_date,
    })

    return result


def get_modis_lst_statistics(
    start_date, end_date
):
    collection = get_modis_lst_collection(
        start_date, end_date
    )

    result = calculate_statistics(
        collection, "LST", LST_SCALE
    )

    result.update({
        "source": "MODIS MOD11A2",
        "unit": "Celsius",
        "start_date": start_date,
        "end_date_exclusive": end_date,
    })

    return result
