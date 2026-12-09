
import ee

from backend.services.gee_service import (
    get_quangtri_geometry,
)

from backend.services.modis_service import (
    prepare_ndvi,
    prepare_lst,
)


DATASETS = {
    "ndvi": {
        "dataset": "MODIS/061/MOD13Q1",
        "source": "MODIS MOD13Q1",
        "raw_band": "NDVI",
        "band": "NDVI",
        "scale": 250,
        "prepare": prepare_ndvi,
    },
    "lst": {
        "dataset": "MODIS/061/MOD11A2",
        "source": "MODIS MOD11A2",
        "raw_band": "LST_Day_1km",
        "band": "LST",
        "scale": 1000,
        "prepare": prepare_lst,
    },
}

def get_data_quality(
    indicator,
    start_date,
    end_date,
):
    indicator = indicator.lower()

    if indicator not in DATASETS:
        raise ValueError(
            "Indicator must be ndvi or lst"
        )

    config = DATASETS[indicator]

    geometry = get_quangtri_geometry()

    scale = config["scale"]
    band = config["band"]

    # =====================================
    # 1. Original image collection
    # =====================================

    raw_collection = (
        ee.ImageCollection(config["dataset"])
        .filterBounds(geometry)
        .filterDate(start_date, end_date)
    )

    raw_count = raw_collection.size().getInfo()

    if raw_count == 0:
        return {
            "status": "NO_DATA",
            "indicator": indicator.upper(),
            "source": config["source"],
            "start_date": start_date,
            "end_date_exclusive": end_date,
            "raw_image_count": 0,
            "valid_image_count": 0,
            "valid_pixel_ratio_percent": None,
        }

    projection = (
    ee.Image(raw_collection.first())
    .select(config["raw_band"])
    .projection()
)

    # =====================================
    # 2. Quality masking
    # =====================================

    prepared_collection = raw_collection.map(
        config["prepare"]
    )

    # =====================================
    # 3. Count images with valid pixels
    # =====================================

    def check_image(image):
        image = ee.Image(image)

        pixel_count = image.select(band).reduceRegion(
            reducer=ee.Reducer.count(),
            geometry=geometry,
            crs=projection,
            scale=scale,
            maxPixels=1e10,
            tileScale=4,
        ).get(band)

        pixel_count = ee.Number(
            ee.Algorithms.If(
                pixel_count,
                pixel_count,
                0,
            )
        )

        return image.set(
            "valid_pixel_count",
            pixel_count,
        )

    checked_collection = prepared_collection.map(
        check_image
    )

    valid_collection = checked_collection.filter(
        ee.Filter.gt("valid_pixel_count", 0)
    )

    valid_count = valid_collection.size().getInfo()

    # =====================================
    # 4. Composite and coverage mask
    # =====================================

    composite = (
        prepared_collection
        .select(band)
        .mean()
        .setDefaultProjection(projection)
    )

    valid_mask = (
        composite.mask()
        .unmask(0, False)
        .gt(0)
    )

    pixel_area = ee.Image.pixelArea()

    area_image = (
        pixel_area.rename("total_area")
        .addBands(
            pixel_area.multiply(valid_mask)
            .rename("valid_area")
        )
    )

    area_stats = area_image.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=geometry,
        crs=projection,
        scale=scale,
        maxPixels=1e10,
        tileScale=4,
    ).getInfo()

    total_area_m2 = float(
        area_stats.get("total_area") or 0
    )

    valid_area_m2 = float(
        area_stats.get("valid_area") or 0
    )

    missing_area_m2 = max(
        0,
        total_area_m2 - valid_area_m2,
    )

    # =====================================
    # 5. Count composite pixels
    # =====================================

    pixel_stats = (
        ee.Image.constant(1)
        .rename("total_pixels")
        .addBands(
            valid_mask.rename("valid_pixels")
        )
        .reduceRegion(
            reducer=ee.Reducer.sum(),
            geometry=geometry,
            crs=projection,
            scale=scale,
            maxPixels=1e10,
            tileScale=4,
        )
        .getInfo()
    )

    total_pixels = float(
        pixel_stats.get("total_pixels") or 0
    )

    valid_pixels = float(
        pixel_stats.get("valid_pixels") or 0
    )

    missing_pixels = max(
        0,
        total_pixels - valid_pixels,
    )

    valid_pixel_ratio = (
        valid_pixels / total_pixels * 100
        if total_pixels > 0
        else None
    )

    valid_area_ratio = (
        valid_area_m2 / total_area_m2 * 100
        if total_area_m2 > 0
        else None
    )

    # =====================================
    # 6. Observation completeness
    # =====================================

    observation_count = (
        prepared_collection
        .select(band)
        .count()
        .unmask(0, False)
        .rename("observation_count")
    )

    mean_observations = (
        observation_count.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=geometry,
            crs=projection,
            scale=scale,
            maxPixels=1e10,
            tileScale=4,
        )
        .getInfo()
        .get("observation_count")
    )

    observation_ratio = (
        float(mean_observations) / raw_count * 100
        if mean_observations is not None
        else None
    )

    # =====================================
    # 7. Return quality report
    # =====================================

    return {
        "status": (
            "SUCCESS"
            if valid_count > 0 and valid_area_m2 > 0
            else "NO_VALID_PIXELS"
        ),

        "indicator": indicator.upper(),
        "source": config["source"],
        "dataset": config["dataset"],

        "start_date": start_date,
        "end_date_exclusive": end_date,

        "scale_m": scale,

        "raw_image_count": raw_count,
        "valid_image_count": valid_count,

        "removed_image_count": (
            raw_count - valid_count
        ),

        "image_retention_percent": (
            valid_count / raw_count * 100
        ),

        "total_pixels": total_pixels,
        "valid_pixels": valid_pixels,
        "missing_pixels": missing_pixels,

        "valid_pixel_ratio_percent": (
            valid_pixel_ratio
        ),

        "total_area_km2": (
            total_area_m2 / 1e6
        ),

        "valid_area_km2": (
            valid_area_m2 / 1e6
        ),

        "missing_area_km2": (
            missing_area_m2 / 1e6
        ),

        "valid_area_ratio_percent": (
            valid_area_ratio
        ),

        "mean_valid_observations": (
            mean_observations
        ),

        "valid_observation_ratio_percent": (
            observation_ratio
        ),

        "coverage_definition": (
            "At least one valid observation "
            "during the selected period"
        ),
    }


def get_ndvi_quality(start_date, end_date):
    return get_data_quality(
        "ndvi",
        start_date,
        end_date,
    )


def get_lst_quality(start_date, end_date):
    return get_data_quality(
        "lst",
        start_date,
        end_date,
    )
