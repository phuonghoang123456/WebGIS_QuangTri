
import ee

from datetime import date, timedelta

from backend.services.gee_service import (
    get_quangtri_geometry,
)

from backend.services.modis_service import (
    prepare_ndvi,
    prepare_lst,
)


NDVI_DATASET = "MODIS/061/MOD13Q1"
LST_DATASET = "MODIS/061/MOD11A2"

# Preliminary technical thresholds.
MIN_NDVI_COVERAGE = 0.5
MIN_JOINT_COVERAGE = 50.0


def get_month_period(year, month):
    start = date(year, month, 1)

    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)

    return start.isoformat(), end.isoformat()


def validate_month(start_date, end_date):
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    expected_start, expected_end = get_month_period(
        start.year,
        start.month,
    )

    if (
        start_date != expected_start
        or end_date != expected_end
    ):
        raise ValueError(
            "The selected period must be one full month"
        )

    if not 2010 <= start.year <= 2100:
        raise ValueError(
            "Year must be between 2010 and 2100"
        )



def get_weighted_composite(
    collection,
    band,
    start_date,
    end_date,
    composite_days,
    projection,
):
    period_start = ee.Date(start_date)
    period_end = ee.Date(end_date)

    def apply_weight(image):
        image = ee.Image(image)

        image_start = ee.Date(
            image.get("system:time_start")
        )

        year_end = ee.Date.fromYMD(
            image_start.get("year").add(1),
            1,
            1,
        )

        nominal_end = image_start.advance(
            composite_days,
            "day",
        )

        image_end = ee.Date(
            nominal_end.millis().min(
                year_end.millis()
            )
        )

        overlap_start = ee.Date(
            image_start.millis().max(
                period_start.millis()
            )
        )

        overlap_end = ee.Date(
            image_end.millis().min(
                period_end.millis()
            )
        )

        weight = (
            overlap_end
            .difference(overlap_start, "day")
            .max(0)
        )

        # Standardize input data type.
        value = (
            image.select(band)
            .toDouble()
        )

        # Weighted pixel values.
        weighted_value = (
            value.multiply(weight)
            .rename("weighted_value")
            .toDouble()
        )

        # Weight of valid observations.
        valid_weight = (
            value.multiply(0)
            .add(weight)
            .rename("valid_weight")
            .toDouble()
        )

        # Ensure homogeneous band types.
        return (
            weighted_value
            .addBands(valid_weight)
            .toDouble()
            .set("overlap_days", weight)
        )

    weighted_collection = (
        collection
        .map(apply_weight)
        .filter(
            ee.Filter.gt("overlap_days", 0)
        )
    )

    totals = (
        weighted_collection
        .sum()
        .toDouble()
        .setDefaultProjection(projection)
    )

    denominator = totals.select(
        "valid_weight"
    )

    composite = (
        totals.select("weighted_value")
        .divide(denominator)
        .updateMask(denominator.gt(0))
        .rename(band)
        .toDouble()
        .setDefaultProjection(projection)
    )

    return composite



def build_harmonized_image(
    start_date,
    end_date,
):
    validate_month(start_date, end_date)

    geometry = get_quangtri_geometry()

    # Include composite periods beginning
    # before the selected month.
    ndvi_search_start = (
        date.fromisoformat(start_date)
        - timedelta(days=15)
    ).isoformat()

    lst_search_start = (
        date.fromisoformat(start_date)
        - timedelta(days=7)
    ).isoformat()

    ndvi_raw = (
        ee.ImageCollection(NDVI_DATASET)
        .filterBounds(geometry)
        .filterDate(
            ndvi_search_start,
            end_date,
        )
    )

    lst_raw = (
        ee.ImageCollection(LST_DATASET)
        .filterBounds(geometry)
        .filterDate(
            lst_search_start,
            end_date,
        )
    )

    counts = ee.Dictionary({
        "ndvi": ndvi_raw.size(),
        "lst": lst_raw.size(),
    }).getInfo()

    if counts["ndvi"] == 0 or counts["lst"] == 0:
        raise ValueError(
            "NDVI or LST source data is unavailable"
        )

    ndvi_projection = (
        ee.Image(ndvi_raw.first())
        .select("NDVI")
        .projection()
    )

    lst_projection = (
        ee.Image(lst_raw.first())
        .select("LST_Day_1km")
        .projection()
    )

    ndvi_prepared = ndvi_raw.map(prepare_ndvi)
    lst_prepared = lst_raw.map(prepare_lst)

    # Monthly overlap-weighted composites.
    ndvi_monthly = get_weighted_composite(
        ndvi_prepared,
        "NDVI",
        start_date,
        end_date,
        16,
        ndvi_projection,
    )

    lst_monthly = get_weighted_composite(
        lst_prepared,
        "LST",
        start_date,
        end_date,
        8,
        lst_projection,
    )

    # Aggregate NDVI to the native LST grid.
    ndvi_aligned = (
        ndvi_monthly.reduceResolution(
            reducer=ee.Reducer.mean(),
            maxPixels=1024,
        )
        .reproject(crs=lst_projection)
        .rename("NDVI")
    )

    # Fraction of valid fine-resolution NDVI
    # pixels inside each coarse grid cell.
    ndvi_coverage = (
        ndvi_monthly.mask()
        .unmask(0, False)
        .setDefaultProjection(ndvi_projection)
        .reduceResolution(
            reducer=ee.Reducer.mean(),
            maxPixels=1024,
        )
        .reproject(crs=lst_projection)
        .rename("NDVI_COVERAGE")
    )

    ndvi_aligned = ndvi_aligned.updateMask(
        ndvi_coverage.gte(MIN_NDVI_COVERAGE)
    )

    lst_aligned = (
        lst_monthly
        .reproject(crs=lst_projection)
        .rename("LST")
    )

    # Retain only locations where both
    # indicators are valid.
    joint_mask = (
        ndvi_aligned.mask()
        .And(lst_aligned.mask())
    )

    harmonized = (
        ndvi_aligned
        .addBands(lst_aligned)
        .updateMask(joint_mask)
        .addBands(
            ndvi_coverage.updateMask(joint_mask)
        )
        .clip(geometry)
        .set({
            "start_date": start_date,
            "end_date_exclusive": end_date,
            "ndvi_candidate_image_count": counts["ndvi"],
            "lst_candidate_image_count": counts["lst"],
            "temporal_resolution": "monthly",
        })
    )

    return harmonized


def get_harmonization_statistics(
    start_date,
    end_date,
):
    geometry = get_quangtri_geometry()

    image = build_harmonized_image(
        start_date,
        end_date,
    )

    projection = image.select("LST").projection()

    metadata = ee.Dictionary({
        "crs": projection.crs(),
        "scale_m": projection.nominalScale(),
        "ndvi_candidate_image_count": image.get(
            "ndvi_candidate_image_count"
        ),
        "lst_candidate_image_count": image.get(
            "lst_candidate_image_count"
        ),
    }).getInfo()

    joint_mask = (
        image.select("NDVI")
        .mask()
        .unmask(0, False)
        .gt(0)
    )

    pixel_area = ee.Image.pixelArea()

    area_image = (
        pixel_area.rename("total_area")
        .addBands(
            pixel_area.multiply(joint_mask)
            .rename("joint_valid_area")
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

    valid_area = float(
        area_stats.get("joint_valid_area") or 0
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

    stats = (
        image.select(["NDVI", "LST"])
        .reduceRegion(
            reducer=reducer,
            geometry=geometry,
            crs=projection,
            maxPixels=1e10,
            tileScale=4,
        )
        .getInfo()
    )

    sample_count = (
        image.select("NDVI")
        .reduceRegion(
            reducer=ee.Reducer.count(),
            geometry=geometry,
            crs=projection,
            maxPixels=1e10,
            tileScale=4,
        )
        .getInfo()
        .get("NDVI")
    )

    if valid_area <= 0:
        status = "NO_VALID_PIXELS"
    elif coverage < MIN_JOINT_COVERAGE:
        status = "LOW_COVERAGE"
    else:
        status = "SUCCESS"

    return {
        "status": status,

        "start_date": start_date,
        "end_date_exclusive": end_date,

        "ndvi_source": "MODIS MOD13Q1",
        "lst_source": "MODIS MOD11A2",

        "target_grid": "Native MOD11A2 grid",
        "crs": metadata["crs"],
        "scale_m": metadata["scale_m"],

        "temporal_resolution": "monthly",

        "temporal_method": (
            "Composite overlap-day weighted mean"
        ),

        "spatial_method": (
            "NDVI aggregated by mean "
            "to native LST grid"
        ),

        "ndvi_candidate_image_count": metadata[
            "ndvi_candidate_image_count"
        ],

        "lst_candidate_image_count": metadata[
            "lst_candidate_image_count"
        ],

        "minimum_ndvi_cell_coverage_percent": (
            MIN_NDVI_COVERAGE * 100
        ),

        "minimum_joint_coverage_percent": (
            MIN_JOINT_COVERAGE
        ),

        "total_area_km2": total_area / 1e6,

        "joint_valid_area_km2": (
            valid_area / 1e6
        ),

        "missing_area_km2": (
            missing_area / 1e6
        ),

        "joint_valid_area_percent": coverage,

        "paired_pixel_count": int(
            sample_count or 0
        ),

        "ndvi": {
            "mean": stats.get("NDVI_mean"),
            "min": stats.get("NDVI_min"),
            "max": stats.get("NDVI_max"),
            "std_dev": stats.get("NDVI_stdDev"),
        },

        "lst": {
            "mean": stats.get("LST_mean"),
            "min": stats.get("LST_min"),
            "max": stats.get("LST_max"),
            "std_dev": stats.get("LST_stdDev"),
        },

        "quality_warning": (
            "No paired valid pixels"
            if valid_area <= 0
            else (
                "Joint coverage below "
                "preliminary threshold"
                if coverage < MIN_JOINT_COVERAGE
                else None
            )
        ),
    }
