
import csv
import math

from functools import lru_cache
from pathlib import Path

from backend.services.tvdi_config import (
    get_tvdi_config,
    get_regression_parameters,
)

from backend.services.tvdi_sampling_service import (
    extract_ndvi_lst_samples,
)

from backend.services.tvdi_regression_service import (
    fit_tvdi_edges,
)

from backend.services.tvdi_calculation_service import (
    build_tvdi_image,
    calculate_sample_statistics,
    get_tvdi_spatial_statistics,
    DROUGHT_CLASSES,
)

from backend.services.data_harmonization_service import (
    build_harmonized_image,
    get_month_period,
)


ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data" / "tvdi"


ACCEPTED_STATUSES = (
    "SUCCESS",
    "FIT_WARNING",
)


EXPERIMENT_FILES = {
    "sensitivity": (
        DATA_DIR
        / "sensitivity"
        / "tvdi_sensitivity_all.csv"
    ),

    "resolution": (
        DATA_DIR
        / "resolution"
        / "tvdi_resolution_all.csv"
    ),

    "parameter_evaluation": (
        DATA_DIR
        / "evaluation"
        / "parameter_evaluation.csv"
    ),

    "resolution_evaluation": (
        DATA_DIR
        / "evaluation"
        / "resolution_evaluation.csv"
    ),
}


def validate_period(year, month):
    config = get_tvdi_config()

    if not (
        config["start_year"]
        <= year
        <= config["end_year"]
    ):
        raise ValueError(
            "Year must be between 2010 and 2025"
        )

    if not 1 <= month <= 12:
        raise ValueError(
            "Month must be between 1 and 12"
        )


@lru_cache(maxsize=12)
def get_monthly_analysis(year, month):
    validate_period(year, month)

    config = get_tvdi_config()

    sampling = extract_ndvi_lst_samples(
        year,
        month,
        min_ndvi=config["ndvi_min"],
        max_ndvi=config["ndvi_max"],
    )

    samples = sampling["samples"]

    metadata = {
        key: value
        for key, value in sampling.items()
        if key != "samples"
    }

    result = {
        "year": year,

        "month": month,

        "period": f"{year}-{month:02d}",

        "configuration": config,

        "sampling": metadata,

        "samples": samples,

        "regression": None,

        "sample_statistics": None,

        "spatial_statistics": None,

        "warnings": list(
            sampling.get("warnings", [])
        ),

        "status": sampling["status"],
    }

    if sampling["status"] in (
        "NO_VALID_PIXELS",
        "INSUFFICIENT_SAMPLES",
    ):
        return result

    parameters = get_regression_parameters()

    regression = fit_tvdi_edges(
        samples,

        **parameters,

        min_samples_per_bin=config[
            "minimum_samples_per_bin"
        ],

        min_valid_bins=config[
            "minimum_valid_bins"
        ],

        min_ndvi=config["ndvi_min"],

        max_ndvi=config["ndvi_max"],
    )

    result["regression"] = regression

    result["warnings"].extend(
        regression.get("warnings", [])
    )

    if regression["status"] not in ACCEPTED_STATUSES:

        result["status"] = regression["status"]

        return result

    result["sample_statistics"] = (
        calculate_sample_statistics(
            samples,
            regression,
        )
    )

    start_date, end_date = get_month_period(
        year,
        month,
    )

    harmonized = build_harmonized_image(
        start_date,
        end_date,
    )

    tvdi_image = build_tvdi_image(
        harmonized,
        regression,
    )

    spatial = get_tvdi_spatial_statistics(
        tvdi_image
    )

    result["spatial_statistics"] = spatial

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


def get_analysis(year, month):
    result = get_monthly_analysis(
        year,
        month,
    )

    return {
        key: value
        for key, value in result.items()
        if key != "samples"
    }


def get_scatter_data(year, month):
    result = get_monthly_analysis(
        year,
        month,
    )

    return {
        "year": year,

        "month": month,

        "period": result["period"],

        "status": result["status"],

        "sample_count": len(
            result["samples"]
        ),

        "samples": result["samples"],

        "regression": result["regression"],

        "warnings": result["warnings"],
    }


def get_tvdi_tiles(year, month):
    result = get_monthly_analysis(
        year,
        month,
    )

    regression = result["regression"]

    spatial = result["spatial_statistics"]

    response = {
        "year": year,

        "month": month,

        "period": result["period"],

        "status": result["status"],

        "tile_url": None,

        "legend": DROUGHT_CLASSES,

        "warnings": result["warnings"],
    }

    if regression is None:
        return response

    if regression["status"] not in ACCEPTED_STATUSES:
        return response

    if spatial is None:
        return response

    if spatial["valid_area_km2"] <= 0:
        return response

    start_date, end_date = get_month_period(
        year,
        month,
    )

    harmonized = build_harmonized_image(
        start_date,
        end_date,
    )

    image = build_tvdi_image(
        harmonized,
        regression,
    )

    palette = [
        item["color"].lstrip("#")
        for item in DROUGHT_CLASSES
    ]

    map_id = image.select(
        "DROUGHT_CLASS"
    ).getMapId({
        "min": 1,
        "max": 5,
        "palette": palette,
    })

    response["tile_url"] = (
        map_id["tile_fetcher"].url_format
    )

    response["coverage_percent"] = (
        spatial["coverage_percent"]
    )

    response["valid_area_km2"] = (
        spatial["valid_area_km2"]
    )

    response["scale_m"] = (
        result["sampling"]["scale_m"]
    )

    return response


def get_experiment_file(dataset):
    if dataset not in EXPERIMENT_FILES:
        raise ValueError(
            "Invalid experiment dataset"
        )

    path = EXPERIMENT_FILES[dataset]

    if not path.is_file():
        raise FileNotFoundError(
            path.name
        )

    return path


def convert_csv_value(value):
    if value is None or value == "":
        return None

    if value.lower() == "true":
        return True

    if value.lower() == "false":
        return False

    try:
        return int(value)

    except ValueError:
        pass

    try:
        number = float(value)

        if math.isfinite(number):
            return number

        return None

    except ValueError:
        return value


def read_experiment_data(dataset):
    path = get_experiment_file(
        dataset
    )

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as file:

        reader = csv.DictReader(file)

        records = [
            {
                key: convert_csv_value(value)
                for key, value in row.items()
            }

            for row in reader
        ]

    return {
        "status": "SUCCESS",

        "dataset": dataset,

        "record_count": len(records),

        "records": records,
    }


def get_evaluation_data():
    return {
        "status": "SUCCESS",

        "configuration": get_tvdi_config(),

        "parameter_evaluation": (
            read_experiment_data(
                "parameter_evaluation"
            )
        ),

        "resolution_evaluation": (
            read_experiment_data(
                "resolution_evaluation"
            )
        ),
    }


def clear_analysis_cache():
    get_monthly_analysis.cache_clear()
