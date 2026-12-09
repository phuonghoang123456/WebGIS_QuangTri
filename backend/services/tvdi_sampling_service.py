
import math

import ee
import numpy as np

from backend.services.gee_service import (
    get_quangtri_geometry,
)

from backend.services.data_harmonization_service import (
    build_harmonized_image,
    get_month_period,
)


DEFAULT_MAX_SAMPLES = 4500
MAX_ALLOWED_SAMPLES = 4500

MIN_SAMPLE_COUNT = 300

MIN_JOINT_COVERAGE = 50.0

MIN_NDVI = 0.1
MAX_NDVI = 1.0

RANDOM_SEED = 42


def extract_ndvi_lst_samples(
    year,
    month,
    max_samples=DEFAULT_MAX_SAMPLES,
    min_ndvi=MIN_NDVI,
    max_ndvi=MAX_NDVI,
):
    if not 2010 <= year <= 2025:
        raise ValueError(
            "Year must be between 2010 and 2025"
        )

    if not 1 <= month <= 12:
        raise ValueError(
            "Month must be between 1 and 12"
        )

    if not 1 <= max_samples <= MAX_ALLOWED_SAMPLES:
        raise ValueError(
            f"Maximum sample count must be "
            f"between 1 and {MAX_ALLOWED_SAMPLES}"
        )

    if not -1 <= min_ndvi < max_ndvi <= 1:
        raise ValueError(
            "Invalid NDVI range"
        )

    start_date, end_date = get_month_period(
        year,
        month,
    )

    geometry = get_quangtri_geometry()

    harmonized = build_harmonized_image(
        start_date,
        end_date,
    )

    image = harmonized.select(
        ["NDVI", "LST"]
    )

    projection = image.select(
        "LST"
    ).projection()

    metadata = ee.Dictionary({
        "crs": projection.crs(),
        "scale_m": projection.nominalScale(),
    }).getInfo()

    joint_mask = (
        image.select("NDVI")
        .mask()
        .unmask(0, False)
        .gt(0)
    )

    ndvi = image.select("NDVI")

    vegetation_mask = (
        ndvi.gte(min_ndvi)
        .And(ndvi.lte(max_ndvi))
    )

    eligible_image = image.updateMask(
        vegetation_mask
    )

    eligible_mask = (
        eligible_image.select("NDVI")
        .mask()
        .unmask(0, False)
        .gt(0)
    )

    pixel_area = ee.Image.pixelArea()

    area_image = (
        pixel_area.rename("total_area")
        .addBands(
            pixel_area.multiply(joint_mask)
            .rename("joint_area")
        )
        .addBands(
            pixel_area.multiply(eligible_mask)
            .rename("eligible_area")
        )
    )

    area_stats = area_image.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=geometry,
        crs=projection,
        maxPixels=1e10,
        tileScale=4,
    ).getInfo()

    total_area = float(
        area_stats.get("total_area") or 0
    )

    joint_area = float(
        area_stats.get("joint_area") or 0
    )

    eligible_area = float(
        area_stats.get("eligible_area") or 0
    )

    joint_coverage = (
        joint_area / total_area * 100
        if total_area > 0
        else 0
    )

    eligible_coverage = (
        eligible_area / total_area * 100
        if total_area > 0
        else 0
    )

    pixel_count = eligible_image.select(
        "NDVI"
    ).reduceRegion(
        reducer=ee.Reducer.count(),
        geometry=geometry,
        crs=projection,
        maxPixels=1e10,
        tileScale=4,
    ).getInfo()

    eligible_pixel_count = int(
        pixel_count.get("NDVI") or 0
    )

    samples = []

    if eligible_pixel_count > 0:

        sample_collection = eligible_image.sample(
            region=geometry,
            projection=projection,
            numPixels=max_samples,
            seed=RANDOM_SEED,
            dropNulls=True,
            tileScale=4,
            geometries=False,
        ).limit(max_samples)

        features = sample_collection.getInfo().get(
            "features",
            [],
        )

        for feature in features:
            properties = feature.get(
                "properties",
                {},
            )

            ndvi_value = properties.get("NDVI")
            lst_value = properties.get("LST")

            if ndvi_value is None:
                continue

            if lst_value is None:
                continue

            ndvi_value = float(ndvi_value)
            lst_value = float(lst_value)

            if not math.isfinite(ndvi_value):
                continue

            if not math.isfinite(lst_value):
                continue

            if not min_ndvi <= ndvi_value <= max_ndvi:
                continue

            samples.append({
                "ndvi": ndvi_value,
                "lst": lst_value,
            })

    sample_count = len(samples)

    warnings = []

    if joint_coverage < MIN_JOINT_COVERAGE:
        warnings.append(
            "Joint coverage below 50 percent"
        )

    if sample_count < MIN_SAMPLE_COUNT:
        warnings.append(
            "Insufficient samples for "
            "preliminary edge fitting"
        )

    if sample_count == 0:
        status = "NO_VALID_PIXELS"

    elif sample_count < MIN_SAMPLE_COUNT:
        status = "INSUFFICIENT_SAMPLES"

    elif joint_coverage < MIN_JOINT_COVERAGE:
        status = "LOW_COVERAGE"

    else:
        status = "SUCCESS"

    statistics = None

    if samples:
        ndvi_values = np.array([
            row["ndvi"]
            for row in samples
        ])

        lst_values = np.array([
            row["lst"]
            for row in samples
        ])

        statistics = {
            "ndvi_min": float(
                np.min(ndvi_values)
            ),
            "ndvi_max": float(
                np.max(ndvi_values)
            ),
            "ndvi_mean": float(
                np.mean(ndvi_values)
            ),
            "ndvi_std": float(
                np.std(ndvi_values)
            ),
            "lst_min": float(
                np.min(lst_values)
            ),
            "lst_max": float(
                np.max(lst_values)
            ),
            "lst_mean": float(
                np.mean(lst_values)
            ),
            "lst_std": float(
                np.std(lst_values)
            ),
        }

    return {
        "status": status,

        "year": year,
        "month": month,

        "period": f"{year}-{month:02d}",

        "start_date": start_date,
        "end_date_exclusive": end_date,

        "ndvi_source": "MODIS MOD13Q1",
        "lst_source": "MODIS MOD11A2",

        "crs": metadata["crs"],
        "scale_m": metadata["scale_m"],

        "minimum_ndvi": min_ndvi,
        "maximum_ndvi": max_ndvi,

        "total_area_km2": total_area / 1e6,

        "joint_valid_area_km2": (
            joint_area / 1e6
        ),

        "eligible_area_km2": (
            eligible_area / 1e6
        ),

        "joint_coverage_percent": (
            joint_coverage
        ),

        "eligible_coverage_percent": (
            eligible_coverage
        ),

        "eligible_pixel_count": (
            eligible_pixel_count
        ),

        "maximum_samples": max_samples,

        "sample_count": sample_count,

        "minimum_sample_count": (
            MIN_SAMPLE_COUNT
        ),

        "random_seed": RANDOM_SEED,

        "statistics": statistics,

        "warnings": warnings,

        "samples": samples,
    }
