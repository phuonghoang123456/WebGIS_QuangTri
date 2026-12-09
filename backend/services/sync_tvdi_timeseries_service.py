
import json
from pathlib import Path

from backend.services.sync_data_harmonization_service import (
    build_harmonized_image,
    get_month_period,
)

from backend.services.tvdi_calculation_service import (
    build_tvdi_image,
    get_tvdi_spatial_statistics,
)


ROOT = Path(__file__).resolve().parents[2]

REFERENCE_FILE = (
    ROOT
    / "data"
    / "trends"
    / "reference"
    / "tvdi_reference_2010_2025.json"
)

OUTPUT_DIR = (
    ROOT
    / "data"
    / "trends"
    / "tvdi"
    / "monthly"
)

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

MIN_COVERAGE = 50.0

ACCEPTED_REFERENCE_STATUSES = (
    "SUCCESS",
)


def load_references():

    if not REFERENCE_FILE.is_file():

        raise FileNotFoundError(
            REFERENCE_FILE
        )

    with REFERENCE_FILE.open(
        "r",
        encoding="utf-8",
    ) as file:

        records = json.load(file)

    references = {
        int(row["month"]): row
        for row in records
    }

    if (
        len(records) != 12
        or set(references) != set(range(1, 13))
    ):

        raise ValueError(
            "Expected 12 monthly references"
        )

    return references


def save_json(path, data):

    temporary = path.with_suffix(
        ".json.tmp"
    )

    with temporary.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            data,
            file,
            ensure_ascii=False,
            indent=4,
            allow_nan=False,
        )

    temporary.replace(path)


def create_empty_result(
    year,
    month,
    joint_coverage,
    reference,
):

    return {

        "year": year,

        "month": month,

        "period": f"{year}-{month:02d}",

        "reference_id": (
            f"REF_{month:02d}"
        ),

        "reference_status": (
            reference.get("status")
        ),

        "configuration_id": "C05_S01",

        "joint_coverage_percent": (
            joint_coverage
        ),

        "tvdi_mean": None,

        "tvdi_min": None,

        "tvdi_max": None,

        "tvdi_std_dev": None,

        "tvdi_coverage_percent": None,

        "tvdi_valid_area_km2": None,

        "tvdi_missing_area_km2": None,

        "total_area_km2": None,

        "clipped_area_percent": None,

        "severe_drought_area_km2": None,

        "severe_drought_percent_valid": None,

        "severe_drought_percent_total": None,

        "tvdi_valid": False,

        "classes": [],

        "status": "NOT_CALCULATED",

        "warnings": [],
    }


def calculate_monthly_reference_tvdi(
    year,
    month,
    joint_coverage,
    reference,
):

    if not 2010 <= year <= 2100:

        raise ValueError(
            "Invalid year"
        )

    if not 1 <= month <= 12:

        raise ValueError(
            "Invalid month"
        )

    result = create_empty_result(
        year,
        month,
        joint_coverage,
        reference,
    )

    if reference.get("status") not in (
        ACCEPTED_REFERENCE_STATUSES
    ):

        result["status"] = (
            "NO_VALID_REFERENCE"
        )

        result["warnings"].append(
            "Monthly reference is unavailable"
        )

        return result

    regression = reference.get(
        "regression"
    )

    if not regression:

        result["status"] = (
            "NO_VALID_REFERENCE"
        )

        return result

    if (
        joint_coverage is None
        or joint_coverage <= 0
    ):

        result["status"] = (
            "NO_VALID_PIXELS"
        )

        return result

    if joint_coverage < MIN_COVERAGE:

        result["warnings"].append(
            "Initial joint coverage below 50%"
        )

    start, end = get_month_period(
        year,
        month,
    )

    harmonized = build_harmonized_image(
        start,
        end,
    )

    image = build_tvdi_image(
        harmonized,
        regression,
    )

    spatial = get_tvdi_spatial_statistics(
        image
    )

    result["spatial_statistics"] = (
        spatial
    )

    result["tvdi_mean"] = spatial.get(
        "mean"
    )

    result["tvdi_min"] = spatial.get(
        "min"
    )

    result["tvdi_max"] = spatial.get(
        "max"
    )

    result["tvdi_std_dev"] = spatial.get(
        "std_dev"
    )

    result["tvdi_coverage_percent"] = (
        spatial.get("coverage_percent")
    )

    result["tvdi_valid_area_km2"] = (
        spatial.get("valid_area_km2")
    )

    result["tvdi_missing_area_km2"] = (
        spatial.get("missing_area_km2")
    )

    result["total_area_km2"] = (
        spatial.get("total_area_km2")
    )

    result["clipped_area_percent"] = (
        spatial.get("clipped_area_percent")
    )

    result["classes"] = (
        spatial.get("classes") or []
    )

    for item in result["classes"]:

        if int(item["id"]) == 5:

            result[
                "severe_drought_area_km2"
            ] = item.get("area_km2")

            result[
                "severe_drought_percent_valid"
            ] = item.get(
                "percent_valid_area"
            )

            result[
                "severe_drought_percent_total"
            ] = item.get(
                "percent_total_area"
            )

    coverage = result[
        "tvdi_coverage_percent"
    ]

    mean = result["tvdi_mean"]

    if (
        spatial.get("status")
        == "NO_VALID_PIXELS"
        or mean is None
        or coverage is None
        or coverage <= 0
    ):

        result["status"] = (
            "NO_VALID_PIXELS"
        )

        return result

    if (
        joint_coverage < MIN_COVERAGE
        or coverage < MIN_COVERAGE
    ):

        result["status"] = (
            "LOW_COVERAGE"
        )

        result["warnings"].append(
            "Final TVDI coverage below "
            "the research quality requirement"
        )

        return result

    result["status"] = "SUCCESS"

    result["tvdi_valid"] = True

    return result
