
import math

import ee

from backend.services.gee_service import (
    get_quangtri_geometry,
)

from backend.services.data_harmonization_service import (
    build_harmonized_image,
    get_month_period,
)

from backend.services.tvdi_regression_service import (
    fit_tvdi_edges,
)

from backend.services.tvdi_calculation_service import (
    build_tvdi_image,
    get_tvdi_spatial_statistics,
)


RESOLUTION_CONFIGS = [
    {"config_id": "S01", "scale_m": None},
    {"config_id": "S02", "scale_m": 1000},
    {"config_id": "S03", "scale_m": 1500},
    {"config_id": "S04", "scale_m": 2000},
]

MAX_SAMPLES = 4500

MIN_SAMPLES = 300

MIN_CELL_COVERAGE = 0.5

RANDOM_SEED = 42


def prepare_resolution(image, target_scale):
    image = image.select(["NDVI", "LST"])

    native_projection = (
        image.select("LST").projection()
    )

    if target_scale is None:
        return image

    target_projection = (
        native_projection.atScale(target_scale)
    )

    joint_mask = (
        image.select("NDVI").mask()
        .And(image.select("LST").mask())
    )

    valid_fraction = (
        joint_mask
        .unmask(0, False)
        .setDefaultProjection(native_projection)
        .reduceResolution(
            reducer=ee.Reducer.mean(),
            maxPixels=1024,
        )
        .reproject(crs=target_projection)
    )

    aggregated = (
        image
        .updateMask(joint_mask)
        .setDefaultProjection(native_projection)
        .reduceResolution(
            reducer=ee.Reducer.mean(),
            maxPixels=1024,
        )
        .reproject(crs=target_projection)
        .updateMask(
            valid_fraction.gte(
                MIN_CELL_COVERAGE
            )
        )
        .clip(get_quangtri_geometry())
    )

    return aggregated


def extract_resolution_samples(image):
    geometry = get_quangtri_geometry()

    projection = (
        image.select("LST").projection()
    )

    ndvi = image.select("NDVI")

    eligible = image.updateMask(
        ndvi.gte(0.1).And(ndvi.lte(1.0))
    )

    collection = (
        eligible.sample(
            region=geometry,
            projection=projection,
            numPixels=MAX_SAMPLES,
            seed=RANDOM_SEED,
            dropNulls=True,
            tileScale=4,
            geometries=False,
        )
        .randomColumn(
            "sample_random",
            RANDOM_SEED,
        )
        .sort("sample_random")
        .limit(MAX_SAMPLES)
    )

    features = collection.getInfo().get(
        "features", []
    )

    samples = []

    for feature in features:

        properties = feature.get(
            "properties", {}
        )

        try:
            ndvi_value = float(
                properties["NDVI"]
            )

            lst_value = float(
                properties["LST"]
            )

        except (
            KeyError,
            ValueError,
            TypeError,
        ):
            continue

        if not math.isfinite(ndvi_value):
            continue

        if not math.isfinite(lst_value):
            continue

        samples.append({
            "ndvi": ndvi_value,
            "lst": lst_value,
        })

    return samples


def get_resolution_coverage(image):
    geometry = get_quangtri_geometry()

    projection = (
        image.select("LST").projection()
    )

    mask = (
        image.select("NDVI").mask()
        .And(image.select("LST").mask())
        .unmask(0, False)
        .gt(0)
    )

    pixel_area = ee.Image.pixelArea()

    area_image = (
        pixel_area.rename("total_area")
        .addBands(
            pixel_area.multiply(mask)
            .rename("valid_area")
        )
    )

    stats = area_image.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=geometry,
        crs=projection,
        maxPixels=1e10,
        tileScale=4,
    ).getInfo()

    total = float(
        stats.get("total_area") or 0
    )

    valid = float(
        stats.get("valid_area") or 0
    )

    return {
        "total_area_km2": total / 1e6,

        "valid_area_km2": valid / 1e6,

        "coverage_percent": (
            valid / total * 100
            if total > 0 else 0
        ),
    }


def evaluate_resolution(
    harmonized,
    configuration,
):
    image = prepare_resolution(
        harmonized,
        configuration["scale_m"],
    )

    projection = (
        image.select("LST").projection()
    )

    scale = float(
        projection.nominalScale().getInfo()
    )

    coverage = get_resolution_coverage(
        image
    )

    samples = extract_resolution_samples(
        image
    )

    result = {
        "config_id": configuration["config_id"],

        "requested_scale_m": (
            configuration["scale_m"]
        ),

        "actual_scale_m": scale,

        "sample_count": len(samples),

        "joint_coverage_percent": (
            coverage["coverage_percent"]
        ),

        "joint_valid_area_km2": (
            coverage["valid_area_km2"]
        ),

        "valid_bin_count": 0,

        "dry_r2": None,
        "wet_r2": None,

        "dry_rmse": None,
        "wet_rmse": None,

        "minimum_temperature_gap": None,

        "tvdi_mean": None,
        "tvdi_std_dev": None,

        "tvdi_coverage_percent": None,

        "tvdi_valid_area_km2": None,

        "severe_drought_area_km2": None,

        "severe_drought_percent_valid": None,

        "severe_drought_percent_total": None,

        "clipped_area_percent": None,

        "regression": None,

        "spatial_statistics": None,

        "warnings": [],
    }

    if coverage["coverage_percent"] < 50:
        result["warnings"].append(
            "Joint coverage below 50 percent"
        )

    if not samples:

        result["status"] = "NO_VALID_PIXELS"

        return result

    if len(samples) < MIN_SAMPLES:

        result["status"] = (
            "INSUFFICIENT_SAMPLES"
        )

        return result

    regression = fit_tvdi_edges(
        samples,
        bin_count=20,
        wet_percentile=5,
        dry_percentile=95,
    )

    result["regression"] = regression

    result["valid_bin_count"] = (
        regression.get(
            "valid_bin_count", 0
        )
    )

    result["warnings"].extend(
        regression.get("warnings", [])
    )

    if regression["status"] not in (
        "SUCCESS",
        "FIT_WARNING",
    ):
        result["status"] = (
            regression["status"]
        )

        return result

    dry = regression["dry_edge"]

    wet = regression["wet_edge"]

    result.update({
        "dry_r2": dry["r2"],
        "wet_r2": wet["r2"],

        "dry_rmse": dry["rmse"],
        "wet_rmse": wet["rmse"],

        "minimum_temperature_gap": (
            regression[
                "minimum_temperature_gap"
            ]
        ),
    })

    tvdi_image = build_tvdi_image(
        image,
        regression,
    )

    spatial = get_tvdi_spatial_statistics(
        tvdi_image
    )

    result["spatial_statistics"] = spatial

    result.update({
        "tvdi_mean": spatial.get("mean"),

        "tvdi_std_dev": spatial.get(
            "std_dev"
        ),

        "tvdi_coverage_percent": spatial.get(
            "coverage_percent"
        ),

        "tvdi_valid_area_km2": spatial.get(
            "valid_area_km2"
        ),

        "clipped_area_percent": spatial.get(
            "clipped_area_percent"
        ),
    })

    for item in spatial.get("classes", []):

        if item["id"] == 5:

            result.update({
                "severe_drought_area_km2": (
                    item["area_km2"]
                ),

                "severe_drought_percent_valid": (
                    item["percent_valid_area"]
                ),

                "severe_drought_percent_total": (
                    item["percent_total_area"]
                ),
            })

    if spatial["status"] == "NO_VALID_PIXELS":

        result["status"] = "NO_VALID_PIXELS"

    elif spatial["status"] == "LOW_COVERAGE":

        result["status"] = "LOW_COVERAGE"

        result["warnings"].append(
            "TVDI coverage below 50 percent"
        )

    elif result["warnings"]:

        result["status"] = "FIT_WARNING"

    else:

        result["status"] = "SUCCESS"

    return result


def evaluate_monthly_resolution(year, month):
    start_date, end_date = get_month_period(
        year,
        month,
    )

    harmonized = build_harmonized_image(
        start_date,
        end_date,
    )

    results = []

    for configuration in RESOLUTION_CONFIGS:

        result = evaluate_resolution(
            harmonized,
            configuration,
        )

        result["year"] = year

        result["month"] = month

        result["period"] = (
            f"{year}-{month:02d}"
        )

        results.append(result)

    baseline = results[0]

    for result in results:

        for metric in (
            "tvdi_mean",
            "tvdi_coverage_percent",
            "severe_drought_area_km2",
        ):

            current = result.get(metric)

            reference = baseline.get(metric)

            result[f"delta_{metric}"] = (
                current - reference
                if current is not None
                and reference is not None
                else None
            )

    return {
        "year": year,

        "month": month,

        "period": f"{year}-{month:02d}",

        "baseline_config": "S01",

        "configuration_count": len(results),

        "bin_count": 20,

        "wet_percentile": 5,

        "dry_percentile": 95,

        "minimum_cell_coverage": (
            MIN_CELL_COVERAGE
        ),

        "results": results,
    }
