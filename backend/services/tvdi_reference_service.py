
import json
from pathlib import Path

import numpy as np
import pandas as pd

from backend.services.tvdi_sampling_service import (
    extract_ndvi_lst_samples,
)

from backend.services.tvdi_regression_service import (
    fit_tvdi_edges,
)


ROOT = Path(__file__).resolve().parents[2]

REFERENCE_DIR = (
    ROOT / "data" / "trends" / "reference"
)

SAMPLE_DIR = REFERENCE_DIR / "samples"

EDGE_DIR = REFERENCE_DIR / "edges"

MONTHLY_FILE = (
    ROOT
    / "data"
    / "trends"
    / "monthly"
    / "monthly_timeseries_2010_2025.csv"
)

SAMPLE_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

EDGE_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

START_YEAR = 2010
END_YEAR = 2025

MIN_COVERAGE = 50.0

MIN_YEAR_SAMPLES = 300

MAX_YEAR_SAMPLES = 1000

MIN_REFERENCE_YEARS = 5

MIN_REFERENCE_SAMPLES = 1500

RANDOM_SEED = 42

BIN_COUNT = 20

WET_PERCENTILE = 5

DRY_PERCENTILE = 95

MIN_TEMPERATURE_GAP = 1.0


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


def get_eligible_periods():

    if not MONTHLY_FILE.exists():

        raise FileNotFoundError(
            MONTHLY_FILE
        )

    frame = pd.read_csv(
        MONTHLY_FILE
    )

    if len(frame) != 192:

        raise ValueError(
            "Expected 192 monthly records"
        )

    if frame.duplicated(
        ["year", "month"]
    ).any():

        raise ValueError(
            "Duplicate monthly periods"
        )

    eligible = frame[

        frame[
            "joint_quality_status"
        ].eq("SUCCESS")

        & frame[
            "joint_coverage_percent"
        ].ge(MIN_COVERAGE)

        & frame[
            "paired_pixel_count"
        ].ge(MIN_YEAR_SAMPLES)
    ].copy()

    return eligible.sort_values(
        ["year", "month"]
    )


def clean_samples(samples):

    frame = pd.DataFrame(samples)

    if frame.empty:

        return pd.DataFrame(
            columns=["ndvi", "lst"]
        )

    frame = frame[[
        "ndvi", "lst"
    ]].copy()

    for column in ("ndvi", "lst"):

        frame[column] = pd.to_numeric(
            frame[column],
            errors="coerce",
        )

    frame = frame.replace(
        [np.inf, -np.inf],
        np.nan,
    ).dropna()

    frame = frame[
        frame["ndvi"].between(
            0.1, 1.0
        )
    ]

    return frame.reset_index(
        drop=True
    )


def get_period_samples(
    year,
    month,
    force=False,
):

    period = f"{year}_{month:02d}"

    csv_path = (
        SAMPLE_DIR
        / f"reference_samples_{period}.csv"
    )

    json_path = (
        SAMPLE_DIR
        / f"reference_samples_{period}.json"
    )

    if (
        not force
        and csv_path.exists()
        and json_path.exists()
    ):

        with json_path.open(
            "r",
            encoding="utf-8",
        ) as file:

            metadata = json.load(file)

        frame = clean_samples(
            pd.read_csv(csv_path)
        )

        if (
            metadata.get("status")
            == "SUCCESS"

            and len(frame)
            == metadata.get("sample_count")

            and len(frame)
            >= MIN_YEAR_SAMPLES

            and metadata.get(
                "joint_coverage_percent", 0
            ) >= MIN_COVERAGE
        ):

            print(
                f"CACHE: {year}-{month:02d}"
            )

            return frame, metadata

    result = extract_ndvi_lst_samples(
        year=year,
        month=month,
        max_samples=4500,
    )

    frame = clean_samples(
        result.get("samples", [])
    )

    coverage = result.get(
        "joint_coverage_percent"
    )

    status = "SUCCESS"

    if len(frame) < MIN_YEAR_SAMPLES:

        status = "INSUFFICIENT_SAMPLES"

    elif (
        coverage is None
        or coverage < MIN_COVERAGE
    ):

        status = "LOW_COVERAGE"

    elif result.get("status") != "SUCCESS":

        status = result.get(
            "status", "UNKNOWN"
        )

    metadata = {

        "year": year,

        "month": month,

        "period": (
            f"{year}-{month:02d}"
        ),

        "status": status,

        "source_status": result.get(
            "status"
        ),

        "sample_count": len(frame),

        "joint_coverage_percent": (
            coverage
        ),

        "scale_m": result.get(
            "scale_m"
        ),

        "random_seed": RANDOM_SEED,
    }

    frame.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig",
    )

    save_json(
        json_path,
        metadata,
    )

    return frame, metadata


def build_month_reference(
    month,
    eligible,
    force=False,
):

    periods = eligible[
        eligible["month"].eq(month)
    ]

    result = {

        "reference_id": (
            f"REF_{month:02d}"
        ),

        "month": month,

        "reference_start_year": (
            START_YEAR
        ),

        "reference_end_year": (
            END_YEAR
        ),

        "configuration_id": (
            "C05_S01"
        ),

        "candidate_years": [
            int(year)
            for year in periods["year"]
        ],

        "used_years": [],

        "excluded_periods": [],

        "year_count": 0,

        "samples_per_year": 0,

        "sample_count": 0,

        "regression": None,

        "status": "NOT_CALCULATED",

        "warnings": [],
    }

    if len(periods) < MIN_REFERENCE_YEARS:

        result["status"] = (
            "INSUFFICIENT_YEARS"
        )

        result["warnings"].append(
            "Fewer than five eligible years"
        )

        return result

    year_frames = []

    for _, row in periods.iterrows():

        year = int(row["year"])

        frame, metadata = get_period_samples(
            year,
            month,
            force=force,
        )

        print(

            f"PERIOD: {year}-{month:02d}",

            "| SAMPLES:", len(frame),

            "| COVERAGE:",

            metadata.get(
                "joint_coverage_percent"
            ),

            "| STATUS:",

            metadata["status"],
        )

        if (
            metadata["status"] != "SUCCESS"
            or len(frame) < MIN_YEAR_SAMPLES
        ):

            result[
                "excluded_periods"
            ].append(metadata)

            continue

        year_frames.append(
            (year, frame)
        )

    result["used_years"] = [
        year
        for year, _ in year_frames
    ]

    result["year_count"] = len(
        year_frames
    )

    if (
        len(year_frames)
        < MIN_REFERENCE_YEARS
    ):

        result["status"] = (
            "INSUFFICIENT_YEARS"
        )

        return result

    # Equal sample counts for every year.
    samples_per_year = min(

        MAX_YEAR_SAMPLES,

        min(
            len(frame)
            for _, frame in year_frames
        ),
    )

    balanced_frames = []

    for year, frame in year_frames:

        selected = frame.sample(
            n=samples_per_year,
            random_state=RANDOM_SEED + year,
        ).copy()

        selected["year"] = year

        selected["month"] = month

        balanced_frames.append(
            selected
        )

    combined = pd.concat(
        balanced_frames,
        ignore_index=True,
    )

    result["samples_per_year"] = (
        samples_per_year
    )

    result["sample_count"] = len(
        combined
    )

    combined.to_csv(

        EDGE_DIR
        / f"reference_balanced_samples_{month:02d}.csv",

        index=False,

        encoding="utf-8-sig",
    )

    if len(combined) < MIN_REFERENCE_SAMPLES:

        result["status"] = (
            "INSUFFICIENT_SAMPLES"
        )

        return result

    samples = combined[[
        "ndvi",
        "lst",
    ]].to_dict(
        orient="records"
    )

    regression = fit_tvdi_edges(

        samples,

        bin_count=BIN_COUNT,

        wet_percentile=WET_PERCENTILE,

        dry_percentile=DRY_PERCENTILE,
    )

    result["regression"] = regression

    result["warnings"].extend(
        regression.get("warnings", [])
    )

    regression_status = regression.get(
        "status"
    )

    if regression_status not in (
        "SUCCESS",
        "FIT_WARNING",
    ):

        result["status"] = (
            regression_status
        )

        return result

    gap = regression.get(
        "minimum_temperature_gap"
    )

    if (
        gap is None
        or gap < MIN_TEMPERATURE_GAP
    ):

        result["status"] = (
            "INVALID_TEMPERATURE_GAP"
        )

        return result

    result["status"] = regression_status

    return result
