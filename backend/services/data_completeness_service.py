
from collections import Counter

from backend.services.data_harmonization_service import (
    get_month_period,
    get_harmonization_statistics,
)


def classify_quality(coverage):
    if coverage is None:
        return "UNKNOWN"

    if coverage >= 90:
        return "VERY_GOOD"

    if coverage >= 75:
        return "GOOD"

    if coverage >= 50:
        return "MODERATE"

    if coverage >= 25:
        return "LOW"

    return "VERY_LOW"


def evaluate_month(year, month):
    start_date, end_date = get_month_period(
        year,
        month,
    )

    result = get_harmonization_statistics(
        start_date,
        end_date,
    )

    coverage = result.get(
        "joint_valid_area_percent"
    )

    ndvi = result.get("ndvi", {})
    lst = result.get("lst", {})

    return {
        "year": year,
        "month": month,
        "period": f"{year}-{month:02d}",

        "start_date": start_date,
        "end_date_exclusive": end_date,

        "status": result.get("status"),

        "quality_level": classify_quality(
            coverage
        ),

        "ndvi_image_count": result.get(
            "ndvi_candidate_image_count"
        ),

        "lst_image_count": result.get(
            "lst_candidate_image_count"
        ),

        "scale_m": result.get("scale_m"),

        "total_area_km2": result.get(
            "total_area_km2"
        ),

        "valid_area_km2": result.get(
            "joint_valid_area_km2"
        ),

        "missing_area_km2": result.get(
            "missing_area_km2"
        ),

        "coverage_percent": coverage,

        "paired_pixel_count": result.get(
            "paired_pixel_count"
        ),

        "ndvi_mean": ndvi.get("mean"),
        "ndvi_min": ndvi.get("min"),
        "ndvi_max": ndvi.get("max"),

        "lst_mean": lst.get("mean"),
        "lst_min": lst.get("min"),
        "lst_max": lst.get("max"),

        "quality_warning": result.get(
            "quality_warning"
        ),

        "error": None,
    }


def summarize_results(records, expected_months):
    successful = [
        row for row in records
        if row.get("status") == "SUCCESS"
    ]

    low_coverage = [
        row for row in records
        if row.get("status") == "LOW_COVERAGE"
    ]

    no_valid_pixels = [
        row for row in records
        if row.get("status") == "NO_VALID_PIXELS"
    ]

    errors = [
        row for row in records
        if row.get("status") == "ERROR"
    ]

    coverages = [
        row["coverage_percent"]
        for row in records
        if row.get("coverage_percent") is not None
        and row.get("status") != "ERROR"
    ]

    quality_counts = Counter(
        row.get("quality_level", "UNKNOWN")
        for row in records
    )

    evaluated = (
        len(successful)
        + len(low_coverage)
        + len(no_valid_pixels)
    )

    return {
        "expected_months": expected_months,

        "processed_months": len(records),

        "evaluated_months": evaluated,

        "remaining_months": max(
            0,
            expected_months - len(records),
        ),

        "successful_months": len(successful),

        "low_coverage_months": len(
            low_coverage
        ),

        "no_valid_pixel_months": len(
            no_valid_pixels
        ),

        "error_months": len(errors),

        "processing_completeness_percent": (
            evaluated / expected_months * 100
            if expected_months > 0
            else 0
        ),

        "threshold_pass_percent": (
            len(successful) / expected_months * 100
            if expected_months > 0
            else 0
        ),

        "mean_coverage_percent": (
            sum(coverages) / len(coverages)
            if coverages
            else None
        ),

        "minimum_coverage_percent": (
            min(coverages)
            if coverages
            else None
        ),

        "maximum_coverage_percent": (
            max(coverages)
            if coverages
            else None
        ),

        "quality_distribution": dict(
            quality_counts
        ),

        "low_coverage_periods": [
            row["period"]
            for row in low_coverage
        ],

        "no_valid_pixel_periods": [
            row["period"]
            for row in no_valid_pixels
        ],

        "error_periods": [
            row["period"]
            for row in errors
        ],
    }
