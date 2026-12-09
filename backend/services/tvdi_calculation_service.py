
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

from backend.services.tvdi_sampling_service import (
    extract_ndvi_lst_samples,
)

from backend.services.tvdi_regression_service import (
    fit_tvdi_edges,
)


MIN_TEMPERATURE_GAP = 1.0

MIN_TVDI_COVERAGE = 50.0


DROUGHT_CLASSES = [
    {
        "id": 1,
        "name": "Rất ẩm",
        "min": 0.0,
        "max": 0.2,
        "color": "#15803d",
    },
    {
        "id": 2,
        "name": "Ẩm",
        "min": 0.2,
        "max": 0.4,
        "color": "#84cc16",
    },
    {
        "id": 3,
        "name": "Bình thường",
        "min": 0.4,
        "max": 0.6,
        "color": "#eab308",
    },
    {
        "id": 4,
        "name": "Khô hạn",
        "min": 0.6,
        "max": 0.8,
        "color": "#f97316",
    },
    {
        "id": 5,
        "name": "Khô hạn nghiêm trọng",
        "min": 0.8,
        "max": 1.0,
        "color": "#dc2626",
    },
]


def calculate_pixel_tvdi(
    ndvi,
    lst,
    regression,
):
    if regression.get("status") not in (
        "SUCCESS",
        "FIT_WARNING",
    ):
        return None

    if not math.isfinite(ndvi):
        return None

    if not math.isfinite(lst):
        return None

    if not (
        regression["fitted_ndvi_min"]
        <= ndvi
        <= regression["fitted_ndvi_max"]
    ):
        return None

    dry = regression["dry_edge"]
    wet = regression["wet_edge"]

    dry_lst = (
        dry["intercept"]
        + dry["slope"] * ndvi
    )

    wet_lst = (
        wet["intercept"]
        + wet["slope"] * ndvi
    )

    gap = dry_lst - wet_lst

    if gap < MIN_TEMPERATURE_GAP:
        return None

    raw_tvdi = (
        (lst - wet_lst) / gap
    )

    tvdi = min(
        1.0,
        max(0.0, raw_tvdi),
    )

    return {
        "ndvi": float(ndvi),
        "lst": float(lst),
        "dry_lst": float(dry_lst),
        "wet_lst": float(wet_lst),
        "temperature_gap": float(gap),
        "raw_tvdi": float(raw_tvdi),
        "tvdi": float(tvdi),
        "was_clipped": (
            raw_tvdi < 0
            or raw_tvdi > 1
        ),
    }


def classify_tvdi(value):
    if value is None:
        return None

    if not math.isfinite(value):
        return None

    if not 0 <= value <= 1:
        return None

    for item in DROUGHT_CLASSES:

        if item["id"] == 5:
            matched = (
                item["min"]
                <= value
                <= item["max"]
            )

        else:
            matched = (
                item["min"]
                <= value
                < item["max"]
            )

        if matched:
            return item["id"]

    return None


def calculate_sample_statistics(
    samples,
    regression,
):
    results = []

    for sample in samples:
        result = calculate_pixel_tvdi(
            float(sample["ndvi"]),
            float(sample["lst"]),
            regression,
        )

        if result is not None:
            results.append(result)

    if not results:
        return {
            "status": "NO_VALID_PIXELS",
            "valid_sample_count": 0,
            "mean": None,
            "min": None,
            "max": None,
            "std_dev": None,
            "clipped_sample_percent": None,
            "classes": [],
        }

    values = np.array([
        row["tvdi"]
        for row in results
    ])

    raw_values = np.array([
        row["raw_tvdi"]
        for row in results
    ])

    below_zero = int(
        np.sum(raw_values < 0)
    )

    above_one = int(
        np.sum(raw_values > 1)
    )

    count = len(results)

    classes = []

    for item in DROUGHT_CLASSES:
        class_count = sum(
            classify_tvdi(value) == item["id"]
            for value in values
        )

        classes.append({
            **item,
            "sample_count": class_count,
            "sample_percent": (
                class_count / count * 100
            ),
        })

    return {
        "status": "SUCCESS",

        "input_sample_count": len(samples),

        "valid_sample_count": count,

        "excluded_sample_count": (
            len(samples) - count
        ),

        "mean": float(np.mean(values)),
        "min": float(np.min(values)),
        "max": float(np.max(values)),
        "std_dev": float(np.std(values)),
        "median": float(np.median(values)),

        "raw_min": float(
            np.min(raw_values)
        ),

        "raw_max": float(
            np.max(raw_values)
        ),

        "below_zero_count": below_zero,

        "above_one_count": above_one,

        "clipped_sample_percent": (
            (below_zero + above_one)
            / count * 100
        ),

        "classes": classes,
    }


def build_tvdi_image(
    harmonized,
    regression,
):
    if regression.get("status") not in (
        "SUCCESS",
        "FIT_WARNING",
    ):
        raise ValueError(
            "Regression is not suitable "
            "for TVDI calculation"
        )

    ndvi = harmonized.select("NDVI")

    lst = harmonized.select("LST")

    dry = regression["dry_edge"]
    wet = regression["wet_edge"]

    dry_lst = (
        ndvi.multiply(dry["slope"])
        .add(dry["intercept"])
        .rename("DRY_LST")
    )

    wet_lst = (
        ndvi.multiply(wet["slope"])
        .add(wet["intercept"])
        .rename("WET_LST")
    )

    gap = dry_lst.subtract(
        wet_lst
    ).rename("TEMPERATURE_GAP")

    supported_ndvi = (
        ndvi.gte(
            regression["fitted_ndvi_min"]
        )
        .And(
            ndvi.lte(
                regression["fitted_ndvi_max"]
            )
        )
    )

    valid_mask = (
        supported_ndvi.And(
            gap.gte(MIN_TEMPERATURE_GAP)
        )
    )

    raw_tvdi = (
        lst.subtract(wet_lst)
        .divide(gap.updateMask(valid_mask))
        .updateMask(valid_mask)
        .rename("TVDI_RAW")
    )

    tvdi = (
        raw_tvdi.clamp(0, 1)
        .rename("TVDI")
    )

    drought_class = (
        tvdi.multiply(0)
        .add(1)
        .where(tvdi.gte(0.2), 2)
        .where(tvdi.gte(0.4), 3)
        .where(tvdi.gte(0.6), 4)
        .where(tvdi.gte(0.8), 5)
        .toByte()
        .rename("DROUGHT_CLASS")
    )

    return (
        tvdi
        .addBands(raw_tvdi)
        .addBands(drought_class)
        .addBands(
            gap.updateMask(valid_mask)
        )
        .clip(get_quangtri_geometry())
    )


def get_tvdi_spatial_statistics(
    image,
):
    geometry = get_quangtri_geometry()

    tvdi = image.select("TVDI")

    raw = image.select("TVDI_RAW")

    drought_class = image.select(
        "DROUGHT_CLASS"
    )

    projection = tvdi.projection()

    valid_mask = (
        tvdi.mask()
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
        .addBands(
            pixel_area.multiply(
                raw.lt(0).unmask(0, False)
            ).rename("below_zero_area")
        )
        .addBands(
            pixel_area.multiply(
                raw.gt(1).unmask(0, False)
            ).rename("above_one_area")
        )
    )

    for item in DROUGHT_CLASSES:

        class_mask = (
            drought_class.eq(item["id"])
            .unmask(0, False)
        )

        area_image = area_image.addBands(
            pixel_area.multiply(class_mask)
            .rename(f'class_{item["id"]}')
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

    valid_area = float(
        area_stats.get("valid_area") or 0
    )

    missing_area = max(
        0,
        total_area - valid_area,
    )

    coverage = (
        valid_area / total_area * 100
        if total_area > 0
        else 0
    )

    if valid_area <= 0:
        return {
            "status": "NO_VALID_PIXELS",
            "total_area_km2": total_area / 1e6,
            "valid_area_km2": 0,
            "missing_area_km2": (
                missing_area / 1e6
            ),
            "coverage_percent": 0,
            "mean": None,
            "min": None,
            "max": None,
            "std_dev": None,
            "classes": [],
        }

    reducer = (
        ee.Reducer.mean()
        .combine(
            reducer2=ee.Reducer.minMax(),
            sharedInputs=True,
        )
        .combine(
            reducer2=ee.Reducer.stdDev(),
            sharedInputs=True,
        )
    )

    stats = tvdi.reduceRegion(
        reducer=reducer,
        geometry=geometry,
        crs=projection,
        maxPixels=1e10,
        tileScale=4,
    ).getInfo()

    raw_stats = raw.reduceRegion(
        reducer=ee.Reducer.minMax(),
        geometry=geometry,
        crs=projection,
        maxPixels=1e10,
        tileScale=4,
    ).getInfo()

    below_zero_area = float(
        area_stats.get(
            "below_zero_area"
        ) or 0
    )

    above_one_area = float(
        area_stats.get(
            "above_one_area"
        ) or 0
    )

    classes = []

    for item in DROUGHT_CLASSES:

        area = float(
            area_stats.get(
                f'class_{item["id"]}'
            ) or 0
        )

        classes.append({
            **item,

            "area_km2": area / 1e6,

            "percent_valid_area": (
                area / valid_area * 100
            ),

            "percent_total_area": (
                area / total_area * 100
                if total_area > 0
                else None
            ),
        })

    status = (
        "LOW_COVERAGE"
        if coverage < MIN_TVDI_COVERAGE
        else "SUCCESS"
    )

    return {
        "status": status,

        "total_area_km2": (
            total_area / 1e6
        ),

        "valid_area_km2": (
            valid_area / 1e6
        ),

        "missing_area_km2": (
            missing_area / 1e6
        ),

        "coverage_percent": coverage,

        "mean": stats.get("TVDI_mean"),

        "min": stats.get("TVDI_min"),

        "max": stats.get("TVDI_max"),

        "std_dev": stats.get(
            "TVDI_stdDev"
        ),

        "raw_min": raw_stats.get(
            "TVDI_RAW_min"
        ),

        "raw_max": raw_stats.get(
            "TVDI_RAW_max"
        ),

        "below_zero_area_km2": (
            below_zero_area / 1e6
        ),

        "above_one_area_km2": (
            above_one_area / 1e6
        ),

        "clipped_area_percent": (
            (below_zero_area + above_one_area)
            / valid_area * 100
        ),

        "classes": classes,
    }


def analyze_monthly_tvdi(
    year,
    month,
    bin_count=20,
    wet_percentile=5,
    dry_percentile=95,
):
    sampling = extract_ndvi_lst_samples(
        year,
        month,
    )

    sampling_metadata = {
        key: value
        for key, value in sampling.items()
        if key != "samples"
    }

    result = {
        "year": year,
        "month": month,
        "period": f"{year}-{month:02d}",
        "sampling": sampling_metadata,
        "regression": None,
        "sample_statistics": None,
        "spatial_statistics": None,
        "warnings": list(
            sampling["warnings"]
        ),
    }

    if sampling["status"] in (
        "NO_VALID_PIXELS",
        "INSUFFICIENT_SAMPLES",
    ):
        return {
            **result,
            "status": sampling["status"],
        }

    regression = fit_tvdi_edges(
        sampling["samples"],
        bin_count=bin_count,
        wet_percentile=wet_percentile,
        dry_percentile=dry_percentile,
    )

    result["regression"] = regression

    result["warnings"].extend(
        regression.get("warnings", [])
    )

    if regression["status"] not in (
        "SUCCESS",
        "FIT_WARNING",
    ):
        return {
            **result,
            "status": regression["status"],
        }

    sample_statistics = (
        calculate_sample_statistics(
            sampling["samples"],
            regression,
        )
    )

    start_date, end_date = (
        get_month_period(year, month)
    )

    harmonized = build_harmonized_image(
        start_date,
        end_date,
    )

    tvdi_image = build_tvdi_image(
        harmonized,
        regression,
    )

    spatial_statistics = (
        get_tvdi_spatial_statistics(
            tvdi_image
        )
    )

    result["sample_statistics"] = (
        sample_statistics
    )

    result["spatial_statistics"] = (
        spatial_statistics
    )

    if spatial_statistics["status"] == (
        "NO_VALID_PIXELS"
    ):
        status = "NO_VALID_PIXELS"

    elif spatial_statistics["status"] == (
        "LOW_COVERAGE"
    ):
        status = "LOW_COVERAGE"

        result["warnings"].append(
            "TVDI valid coverage below "
            "preliminary 50 percent threshold"
        )

    elif result["warnings"]:
        status = "FIT_WARNING"

    else:
        status = "SUCCESS"

    return {
        **result,
        "status": status,
    }
