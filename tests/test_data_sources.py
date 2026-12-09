
import ee

from backend.services.gee_service import (
    initialize_gee,
    get_quangtri_geometry,
)

DATASETS = [
    {
        "name": "CHIRPS",
        "id": "UCSB-CHG/CHIRPS/DAILY",
        "band": "precipitation",
        "scale": 5566,
    },
    {
        "name": "MODIS MOD13Q1",
        "id": "MODIS/061/MOD13Q1",
        "band": "NDVI",
        "scale": 250,
    },
    {
        "name": "MODIS MOD11A2",
        "id": "MODIS/061/MOD11A2",
        "band": "LST_Day_1km",
        "scale": 1000,
    },
    {
        "name": "ERA5-Land",
        "id": "ECMWF/ERA5_LAND/MONTHLY_AGGR",
        "band": "temperature_2m",
        "scale": 11132,
    },
    {
        "name": "ERA5-Land Soil Moisture",
        "id": "ECMWF/ERA5_LAND/MONTHLY_AGGR",
        "band": "volumetric_soil_water_layer_1",
        "scale": 11132,
    },
    {
        "name": "Landsat 8",
        "id": "LANDSAT/LC08/C02/T1_L2",
        "band": "SR_B5",
        "scale": 30,
    },
    {
        "name": "Landsat 9",
        "id": "LANDSAT/LC09/C02/T1_L2",
        "band": "SR_B5",
        "scale": 30,
    },
]

PERIODS = [
    ("2010", "2010-01-01", "2011-01-01"),
    ("2025", "2025-01-01", "2026-01-01"),
]


def test_dataset(dataset, geometry):
    print("\n" + "=" * 65)
    print("DATASET:", dataset["name"])
    print("ID:", dataset["id"])
    print("BAND:", dataset["band"])
    print("SCALE:", dataset["scale"], "m")

    for year, start, end in PERIODS:
        try:
            collection = (
                ee.ImageCollection(dataset["id"])
                .filterBounds(geometry)
                .filterDate(start, end)
            )

            count = collection.size().getInfo()

            print("\nYEAR:", year)
            print("IMAGE_COUNT:", count)

            if count == 0:
                print("STATUS: NO_DATA")
                continue

            first = ee.Image(collection.first())

            bands = first.bandNames().getInfo()

            if dataset["band"] not in bands:
                print("STATUS: BAND_NOT_FOUND")
                continue

            print("BAND_CHECK: OK")

            stats = (
                collection.select(dataset["band"])
                .mean()
                .reduceRegion(
                    reducer=ee.Reducer.mean(),
                    geometry=geometry,
                    scale=dataset["scale"],
                    maxPixels=1e9,
                    tileScale=4,
                )
                .getInfo()
            )

            value = stats.get(dataset["band"])

            print("RAW_MEAN:", value)

            if value is None:
                print("STATUS: NO_VALID_PIXELS")
            else:
                print("STATUS: SUCCESS")

        except Exception as error:
            print("STATUS: ERROR")
            print("ERROR:", str(error))


def main():
    print("WEBGIS QUANG TRI")
    print("DATA SOURCE VERIFICATION")

    try:
        initialize_gee()
        geometry = get_quangtri_geometry()

        print("GEE_CONNECTION: OK")

        area = geometry.area(
            maxError=100
        ).getInfo() / 1e6

        print("AOI_AREA_KM2:", round(area, 2))

    except Exception as error:
        print("GEE_CONNECTION: FAILED")
        print(error)
        return

    for dataset in DATASETS:
        test_dataset(dataset, geometry)

    print("\n" + "=" * 65)
    print("DATA SOURCE TEST COMPLETED")


if __name__ == "__main__":
    main()
