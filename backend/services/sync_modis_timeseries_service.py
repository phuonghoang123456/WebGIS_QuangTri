
import ee
import math

from backend.services.gee_service import (
    get_quangtri_geometry,
)

from backend.services.modis_service import (
    prepare_ndvi,
    prepare_lst,
)

from backend.services.sync_data_harmonization_service import (
    get_weighted_composite,
)


START_YEAR = 2010
END_YEAR = 2100

NDVI_DATASET = "MODIS/061/MOD13Q1"
LST_DATASET = "MODIS/061/MOD11A2"

MIN_COVERAGE_PERCENT = 50.0


def validate_year(year):

    if not START_YEAR <= year <= END_YEAR:

        raise ValueError(
            "Year must be between 2010 and 2100"
        )


def get_image_statistics(
    image,
    band,
    geometry,
    projection,
):

    image = image.select(band)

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

    statistics = image.reduceRegion(
        reducer=reducer,
        geometry=geometry,
        crs=projection,
        maxPixels=1e10,
        tileScale=4,
    )

    pixel_area = ee.Image.pixelArea()

    valid_mask = (
        image.mask()
        .unmask(0, False)
        .gt(0)
    )

    area_image = (
        pixel_area.rename("total_area")
        .addBands(
            pixel_area
            .multiply(valid_mask)
            .rename("valid_area")
        )
    )

    areas = area_image.reduceRegion(
        reducer=ee.Reducer.sum(),
        geometry=geometry,
        crs=projection,
        maxPixels=1e10,
        tileScale=4,
    )

    total_area = ee.Number(
        areas.get("total_area", 0)
    )

    valid_area = ee.Number(
        areas.get("valid_area", 0)
    )

    coverage = ee.Number(
        ee.Algorithms.If(
            total_area.gt(0),
            valid_area.divide(total_area)
            .multiply(100),
            0,
        )
    )

    return (
        ee.Dictionary(statistics)
        .set(
            f"{band}_coverage_percent",
            coverage,
        )
        .set(
            f"{band}_valid_area_km2",
            valid_area.divide(1e6),
        )
        .set(
            f"{band}_total_area_km2",
            total_area.divide(1e6),
        )
    )


def get_yearly_modis_collection(year):

    validate_year(year)

    geometry = get_quangtri_geometry()

    year_start = ee.Date.fromYMD(
        year, 1, 1
    )

    year_end = year_start.advance(
        1, "year"
    )

    ndvi_raw = (
        ee.ImageCollection(NDVI_DATASET)
        .filterBounds(geometry)
        .filterDate(
            year_start.advance(-15, "day"),
            year_end,
        )
    )

    lst_raw = (
        ee.ImageCollection(LST_DATASET)
        .filterBounds(geometry)
        .filterDate(
            year_start.advance(-7, "day"),
            year_end,
        )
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

    def process_month(month):

        month = ee.Number(month).toInt()

        start = ee.Date.fromYMD(
            year, month, 1
        )

        end = start.advance(
            1, "month"
        )

        ndvi_candidates = ndvi_raw.filterDate(
            start.advance(-15, "day"),
            end,
        )

        lst_candidates = lst_raw.filterDate(
            start.advance(-7, "day"),
            end,
        )

        ndvi_count = ndvi_candidates.size()

        lst_count = lst_candidates.size()

        ndvi_prepared = (
            ndvi_candidates.map(prepare_ndvi)
        )

        lst_prepared = (
            lst_candidates.map(prepare_lst)
        )

        empty_ndvi = (
            ee.Image.constant(0)
            .rename("NDVI")
            .updateMask(ee.Image.constant(0))
            .setDefaultProjection(
                ndvi_projection
            )
        )

        empty_lst = (
            ee.Image.constant(0)
            .rename("LST")
            .updateMask(ee.Image.constant(0))
            .setDefaultProjection(
                lst_projection
            )
        )

        ndvi_image = ee.Image(
            ee.Algorithms.If(
                ndvi_count.gt(0),

                get_weighted_composite(
                    ndvi_prepared,
                    "NDVI",
                    start,
                    end,
                    16,
                    ndvi_projection,
                ),

                empty_ndvi,
            )
        )

        lst_image = ee.Image(
            ee.Algorithms.If(
                lst_count.gt(0),

                get_weighted_composite(
                    lst_prepared,
                    "LST",
                    start,
                    end,
                    8,
                    lst_projection,
                ),

                empty_lst,
            )
        )

        ndvi_statistics = get_image_statistics(
            ndvi_image,
            "NDVI",
            geometry,
            ndvi_projection,
        )

        lst_statistics = get_image_statistics(
            lst_image,
            "LST",
            geometry,
            lst_projection,
        )

        properties = ee.Dictionary({

            "year": year,

            "month": month,

            "period": start.format(
                "YYYY-MM"
            ),

            "start_date": start.format(
                "YYYY-MM-dd"
            ),

            "end_date_exclusive": end.format(
                "YYYY-MM-dd"
            ),

            "expected_days": end.difference(
                start, "day"
            ),

            "ndvi_image_count": ndvi_count,

            "lst_image_count": lst_count,

            "ndvi_scale_m": (
                ndvi_projection.nominalScale()
            ),

            "lst_scale_m": (
                lst_projection.nominalScale()
            ),
        })

        properties = (
            properties
            .combine(ndvi_statistics)
            .combine(lst_statistics)
        )

        return ee.Feature(
            None,
            properties,
        )

    return ee.FeatureCollection(
        ee.List.sequence(1, 12)
        .map(process_month)
    )


def clean_number(value):

    if value is None:
        return None

    value = float(value)

    if not math.isfinite(value):
        return None

    return value


def classify_status(value, coverage):

    if value is None:

        return "NO_DATA"

    if coverage is None or coverage <= 0:

        return "NO_VALID_PIXELS"

    if coverage < MIN_COVERAGE_PERCENT:

        return "LOW_COVERAGE"

    return "SUCCESS"


def get_yearly_monthly_modis(year):

    collection = (
        get_yearly_modis_collection(year)
    )

    response = collection.getInfo()

    records = []

    for feature in response.get(
        "features", []
    ):

        row = feature["properties"]

        ndvi_mean = clean_number(
            row.get("NDVI_mean")
        )

        lst_mean = clean_number(
            row.get("LST_mean")
        )

        ndvi_coverage = clean_number(
            row.get("NDVI_coverage_percent")
        )

        lst_coverage = clean_number(
            row.get("LST_coverage_percent")
        )

        ndvi_status = classify_status(
            ndvi_mean,
            ndvi_coverage,
        )

        lst_status = classify_status(
            lst_mean,
            lst_coverage,
        )

        warnings = []

        if ndvi_status != "SUCCESS":

            warnings.append(
                f"NDVI: {ndvi_status}"
            )

        if lst_status != "SUCCESS":

            warnings.append(
                f"LST: {lst_status}"
            )

        if (
            ndvi_mean is None
            and lst_mean is None
        ):

            status = "NO_DATA"

        elif (
            ndvi_status == "SUCCESS"
            and lst_status == "SUCCESS"
        ):

            status = "SUCCESS"

        else:

            status = "INCOMPLETE"

        records.append({

            "year": int(row["year"]),

            "month": int(row["month"]),

            "period": row["period"],

            "start_date": row["start_date"],

            "end_date_exclusive": row[
                "end_date_exclusive"
            ],

            "expected_days": int(
                row["expected_days"]
            ),

            "ndvi_source": NDVI_DATASET,

            "lst_source": LST_DATASET,

            "ndvi_image_count": int(
                row["ndvi_image_count"]
            ),

            "lst_image_count": int(
                row["lst_image_count"]
            ),

            "ndvi_scale_m": clean_number(
                row.get("ndvi_scale_m")
            ),

            "lst_scale_m": clean_number(
                row.get("lst_scale_m")
            ),

            "ndvi_mean": ndvi_mean,

            "ndvi_min": clean_number(
                row.get("NDVI_min")
            ),

            "ndvi_max": clean_number(
                row.get("NDVI_max")
            ),

            "ndvi_std_dev": clean_number(
                row.get("NDVI_stdDev")
            ),

            "lst_mean": lst_mean,

            "lst_min": clean_number(
                row.get("LST_min")
            ),

            "lst_max": clean_number(
                row.get("LST_max")
            ),

            "lst_std_dev": clean_number(
                row.get("LST_stdDev")
            ),

            "ndvi_coverage_percent": (
                ndvi_coverage
            ),

            "lst_coverage_percent": (
                lst_coverage
            ),

            "ndvi_valid_area_km2": clean_number(
                row.get("NDVI_valid_area_km2")
            ),

            "lst_valid_area_km2": clean_number(
                row.get("LST_valid_area_km2")
            ),

            "ndvi_status": ndvi_status,

            "lst_status": lst_status,

            "status": status,

            "warnings": warnings,
        })

    records.sort(
        key=lambda row: row["month"]
    )

    return records
