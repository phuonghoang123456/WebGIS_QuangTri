
import ee

from backend.services.gee_service import (
    get_quangtri_geometry,
)


START_YEAR = 2010
END_YEAR = 2100

ERA5_DATASET = "ECMWF/ERA5_LAND/MONTHLY_AGGR"

CHIRPS_DATASET = "UCSB-CHG/CHIRPS/DAILY"

TEMPERATURE_BAND = "temperature_2m"

SOIL_MOISTURE_BAND = (
    "volumetric_soil_water_layer_1"
)

ERA5_SCALE = 11132

CHIRPS_SCALE = 5566


def validate_year(year):
    if not START_YEAR <= year <= END_YEAR:
        raise ValueError(
            "Year must be between 2010 and 2100"
        )


def get_monthly_climate_collection(year):

    validate_year(year)

    geometry = get_quangtri_geometry()

    start = ee.Date.fromYMD(year, 1, 1)

    end = start.advance(1, "year")

    era5 = (
        ee.ImageCollection(ERA5_DATASET)
        .filterBounds(geometry)
        .filterDate(start, end)
    )

    chirps = (
        ee.ImageCollection(CHIRPS_DATASET)
        .filterBounds(geometry)
        .filterDate(start, end)
        .select("precipitation")
    )

    months = ee.List.sequence(1, 12)

    def process_month(month):

        month = ee.Number(month).toInt()

        month_start = ee.Date.fromYMD(
            year,
            month,
            1,
        )

        month_end = month_start.advance(
            1,
            "month",
        )

        expected_days = month_end.difference(
            month_start,
            "day",
        )

        era5_month = era5.filterDate(
            month_start,
            month_end,
        )

        chirps_month = chirps.filterDate(
            month_start,
            month_end,
        )

        era5_count = era5_month.size()

        chirps_count = chirps_month.size()

        empty_era5 = (
            ee.Image.constant([0, 0])
            .rename([
                TEMPERATURE_BAND,
                SOIL_MOISTURE_BAND,
            ])
            .updateMask(ee.Image.constant(0))
        )

        era5_image = ee.Image(
            ee.Algorithms.If(
                era5_count.gt(0),
                era5_month.select([
                    TEMPERATURE_BAND,
                    SOIL_MOISTURE_BAND,
                ]).mean(),
                empty_era5,
            )
        )

        temperature = (
            era5_image.select(TEMPERATURE_BAND)
            .subtract(273.15)
            .rename("temperature_c")
        )

        soil_moisture = (
            era5_image.select(SOIL_MOISTURE_BAND)
            .rename("soil_moisture")
        )

        era5_statistics = (
            temperature.addBands(soil_moisture)
            .reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=geometry,
                scale=ERA5_SCALE,
                maxPixels=1e10,
                tileScale=4,
            )
        )

        empty_rainfall = (
            ee.Image.constant(0)
            .rename("rainfall_mm")
            .updateMask(ee.Image.constant(0))
        )

        rainfall_image = ee.Image(
            ee.Algorithms.If(
                chirps_count.gt(0),
                chirps_month.sum().rename(
                    "rainfall_mm"
                ),
                empty_rainfall,
            )
        )

        rainfall_statistics = (
            rainfall_image.reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=geometry,
                scale=CHIRPS_SCALE,
                maxPixels=1e10,
                tileScale=4,
            )
        )

        properties = {
            "year": year,

            "month": month,

            "period": month_start.format(
                "YYYY-MM"
            ),

            "start_date": month_start.format(
                "YYYY-MM-dd"
            ),

            "end_date_exclusive": (
                month_end.format("YYYY-MM-dd")
            ),

            "expected_days": expected_days,

            "era5_image_count": era5_count,

            "chirps_image_count": chirps_count,
        }

        properties = (
            ee.Dictionary(properties)
            .combine(era5_statistics)
            .combine(rainfall_statistics)
        )

        return ee.Feature(
            None,
            properties,
        )

    return ee.FeatureCollection(
        months.map(process_month)
    )


def get_yearly_monthly_climate(year):

    collection = (
        get_monthly_climate_collection(year)
    )

    response = collection.getInfo()

    records = []

    for feature in response.get(
        "features",
        [],
    ):

        row = feature["properties"]

        temperature = row.get(
            "temperature_c"
        )

        rainfall = row.get(
            "rainfall_mm"
        )

        soil_moisture = row.get(
            "soil_moisture"
        )

        expected_days = int(
            row["expected_days"]
        )

        chirps_count = int(
            row["chirps_image_count"]
        )

        era5_count = int(
            row["era5_image_count"]
        )

        warnings = []

        if era5_count != 1:
            warnings.append(
                "Unexpected ERA5 monthly image count"
            )

        if chirps_count != expected_days:
            warnings.append(
                "Incomplete CHIRPS daily observations"
            )

        if temperature is None:
            warnings.append(
                "Missing temperature"
            )

        if rainfall is None:
            warnings.append(
                "Missing rainfall"
            )

        if soil_moisture is None:
            warnings.append(
                "Missing soil moisture"
            )

        if all(
            value is None
            for value in (
                temperature,
                rainfall,
                soil_moisture,
            )
        ):

            status = "NO_DATA"

        elif warnings:

            status = "INCOMPLETE"

        else:

            status = "SUCCESS"

        records.append({
            "year": int(row["year"]),

            "month": int(row["month"]),

            "period": row["period"],

            "start_date": row["start_date"],

            "end_date_exclusive": row[
                "end_date_exclusive"
            ],

            "expected_days": expected_days,

            "era5_image_count": era5_count,

            "chirps_image_count": chirps_count,

            "chirps_completeness_percent": (
                chirps_count
                / expected_days
                * 100
            ),

            "temperature_c": temperature,

            "rainfall_mm": rainfall,

            "soil_moisture": soil_moisture,

            "soil_moisture_percent": (
                soil_moisture * 100
                if soil_moisture is not None
                else None
            ),

            "temperature_source": ERA5_DATASET,

            "rainfall_source": CHIRPS_DATASET,

            "soil_moisture_source": ERA5_DATASET,

            "status": status,

            "warnings": warnings,
        })

    records.sort(
        key=lambda item: item["month"]
    )

    return records
