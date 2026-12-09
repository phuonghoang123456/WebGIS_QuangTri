
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

TREND_DIR = ROOT / "data" / "trends"

CHART_DIR = TREND_DIR / "charts"

START_YEAR = 2010
END_YEAR = 2025

ALPHA = 0.05


DATA_FILES = {

    "monthly": (
        TREND_DIR / "monthly"
        / "monthly_timeseries_complete_2010_2025.csv"
    ),

    "annual": (
        TREND_DIR / "annual"
        / "annual_statistics_2010_2025.csv"
    ),

    "seasonal": (
        TREND_DIR / "seasonal"
        / "seasonal_statistics_2010_2025.csv"
    ),

    "calendar_month": (
        TREND_DIR / "results"
        / "calendar_month_statistics_2010_2025.csv"
    ),

    "analysis": (
        TREND_DIR / "results"
        / "corrected_trends_2010_2025.csv"
    ),
}


INDICATORS = {

    "temperature": {
        "name": "Nhiệt độ không khí",
        "column": "temperature_c",
        "valid_column": "temperature_valid",
        "unit": "°C",
        "source": "ERA5-Land",
    },

    "rainfall": {
        "name": "Lượng mưa",
        "column": "rainfall_mm",
        "valid_column": "rainfall_valid",
        "unit": "mm",
        "source": "CHIRPS",
    },

    "soil_moisture": {
        "name": "Độ ẩm đất",
        "column": "soil_moisture",
        "valid_column": "soil_moisture_valid",
        "unit": "m³/m³",
        "source": "ERA5-Land",
    },

    "ndvi": {
        "name": "Chỉ số NDVI",
        "column": "ndvi_mean",
        "valid_column": "ndvi_valid",
        "unit": "NDVI",
        "source": "MODIS MOD13Q1",
    },

    "lst": {
        "name": "Nhiệt độ bề mặt đất",
        "column": "lst_mean",
        "valid_column": "lst_valid",
        "unit": "°C",
        "source": "MODIS MOD11A2",
    },

    "tvdi": {
        "name": "Chỉ số TVDI",
        "column": "tvdi_mean",
        "valid_column": "tvdi_valid",
        "unit": "TVDI",
        "source": "MODIS NDVI-LST",
    },
}


CHART_FILES = {

    f"{period}_{indicator}.png"

    for period in (
        "monthly",
        "annual",
        "seasonal",
    )

    for indicator in INDICATORS
}

CHART_FILES.update({

    "data_quality_heatmap.png",

    "fdr_comparison.png",

    "monthly_trend_heatmap.png",
})


class TrendDataError(Exception):
    pass


def get_data_file(dataset):

    if dataset not in DATA_FILES:

        raise ValueError(
            "Invalid dataset"
        )

    path = DATA_FILES[dataset]

    if not path.is_file():

        raise TrendDataError(
            f"Missing data file: {path.name}"
        )

    return path


def read_dataset(dataset):

    path = get_data_file(dataset)

    return pd.read_csv(path)


def to_records(frame):

    return json.loads(
        frame.to_json(
            orient="records",
            force_ascii=False,
            double_precision=15,
        )
    )


def parse_boolean(series):

    return (
        series.astype(str)
        .str.strip()
        .str.lower()
        .isin(["true", "1", "1.0"])
    )


def validate_indicator(indicator):

    if (
        indicator is not None
        and indicator not in INDICATORS
    ):

        raise ValueError(
            "Invalid indicator"
        )


def validate_year_range(
    start_year,
    end_year,
):

    if not (
        START_YEAR
        <= start_year
        <= end_year
        <= END_YEAR
    ):

        raise ValueError(
            "Year range must be within 2010-2025"
        )


def filter_years(
    frame,
    start_year,
    end_year,
):

    validate_year_range(
        start_year,
        end_year,
    )

    return frame[
        frame["year"].between(
            start_year,
            end_year,
        )
    ].copy()


def get_summary():

    monthly = read_dataset(
        "monthly"
    )

    annual = read_dataset(
        "annual"
    )

    seasonal = read_dataset(
        "seasonal"
    )

    calendar = read_dataset(
        "calendar_month"
    )

    analysis = read_dataset(
        "analysis"
    )

    indicator_summary = []

    for key, config in INDICATORS.items():

        valid = parse_boolean(
            monthly[
                config["valid_column"]
            ]
        )

        count = int(valid.sum())

        indicator_summary.append({

            "indicator": key,

            "name": config["name"],

            "unit": config["unit"],

            "source": config["source"],

            "total_months": len(monthly),

            "valid_months": count,

            "invalid_months": (
                len(monthly) - count
            ),

            "valid_percent": (
                count / len(monthly) * 100
                if len(monthly) else 0
            ),
        })

    evaluated = analysis[
        "p_value_fdr"
    ].notna()

    original_significant = (

        evaluated

        & analysis["p_value"].le(ALPHA)
    )

    fdr_significant = (

        evaluated

        & analysis["p_value_fdr"].le(ALPHA)
    )

    review = parse_boolean(
        analysis[
            "requires_statistical_review"
        ]
    )

    return {

        "status": "SUCCESS",

        "start_year": START_YEAR,

        "end_year": END_YEAR,

        "aoi": (
            "Quảng Trị trước sáp nhập năm 2025"
        ),

        "monthly_records": len(monthly),

        "annual_records": len(annual),

        "seasonal_records": len(seasonal),

        "calendar_month_records": len(calendar),

        "total_trends": len(analysis),

        "evaluated_trends": int(
            evaluated.sum()
        ),

        "not_evaluated_trends": int(
            (~evaluated).sum()
        ),

        "original_significant": int(
            original_significant.sum()
        ),

        "fdr_significant": int(
            fdr_significant.sum()
        ),

        "requires_statistical_review": int(
            review.sum()
        ),

        "chart_count": len(
            get_charts()
        ),

        "indicators": indicator_summary,

        "interpretation_status": {

            str(key): int(value)

            for key, value in analysis[
                "interpretation_status"
            ].value_counts().items()
        },

        "tvdi_status": {

            str(key): int(value)

            for key, value in monthly[
                "tvdi_status"
            ].value_counts().items()
        },

        "warnings": [

            "Không nội suy dữ liệu thiếu.",

            "TVDI chỉ sử dụng các tháng đạt "
            "điều kiện chất lượng.",

            "FDR không thay thế hiệu chỉnh "
            "tự tương quan.",

            "Không có ý nghĩa thống kê không "
            "đồng nghĩa không có biến đổi.",
        ],
    }


def get_monthly_data(
    indicator,
    start_year=2010,
    end_year=2025,
):

    validate_indicator(indicator)

    if indicator is None:

        raise ValueError(
            "Indicator is required"
        )

    config = INDICATORS[indicator]

    frame = filter_years(
        read_dataset("monthly"),
        start_year,
        end_year,
    )

    raw_column = config["column"]

    analysis_column = (
        f"{raw_column}_analysis"
    )

    columns = [

        "year",

        "month",

        "period",

        raw_column,

        analysis_column,

        config["valid_column"],
    ]

    optional_columns = {

        "ndvi": [
            "ndvi_coverage_percent",
            "ndvi_status",
        ],

        "lst": [
            "lst_coverage_percent",
            "lst_status",
        ],

        "tvdi": [
            "tvdi_coverage_percent",
            "tvdi_status",
            "reference_status",
            "severe_drought_area_km2",
            "severe_drought_percent_total",
        ],
    }

    for column in optional_columns.get(
        indicator,
        [],
    ):

        if column in frame.columns:

            columns.append(column)

    selected = frame[columns].copy()

    selected = selected.rename(
        columns={

            raw_column: "raw_value",

            analysis_column: "value",

            config["valid_column"]: "valid",
        }
    )

    selected["valid"] = parse_boolean(
        selected["valid"]
    )

    selected = selected.sort_values(
        ["year", "month"]
    )

    return {

        "indicator": indicator,

        "name": config["name"],

        "unit": config["unit"],

        "source": config["source"],

        "start_year": start_year,

        "end_year": end_year,

        "total_records": len(selected),

        "valid_records": int(
            selected["valid"].sum()
        ),

        "records": to_records(selected),
    }


def get_annual_data(
    indicator=None,
    start_year=2010,
    end_year=2025,
):

    validate_indicator(indicator)

    frame = filter_years(
        read_dataset("annual"),
        start_year,
        end_year,
    )

    if indicator:

        frame = frame[
            frame["indicator"].eq(
                indicator
            )
        ]

    return {

        "total_records": len(frame),

        "records": to_records(frame),
    }


def get_seasonal_data(
    indicator=None,
    season=None,
    start_year=2010,
    end_year=2025,
):

    validate_indicator(indicator)

    if season not in (
        None,
        "DRY",
        "RAINY",
    ):

        raise ValueError(
            "Invalid season"
        )

    frame = filter_years(
        read_dataset("seasonal"),
        start_year,
        end_year,
    )

    if indicator:

        frame = frame[
            frame["indicator"].eq(
                indicator
            )
        ]

    if season:

        frame = frame[
            frame["season"].eq(
                season
            )
        ]

    return {

        "total_records": len(frame),

        "records": to_records(frame),
    }


def get_calendar_month_data(
    indicator=None,
    month=None,
):

    validate_indicator(indicator)

    if month is not None:

        if not 1 <= month <= 12:

            raise ValueError(
                "Invalid month"
            )

    frame = read_dataset(
        "calendar_month"
    )

    if indicator:

        frame = frame[
            frame["indicator"].eq(
                indicator
            )
        ]

    if month is not None:

        frame = frame[
            frame["month"].eq(month)
        ]

    return {

        "start_year": START_YEAR,

        "end_year": END_YEAR,

        "total_records": len(frame),

        "records": to_records(frame),
    }


def get_trend_analysis(
    indicator=None,
    period_type=None,
    significant_only=False,
):

    validate_indicator(indicator)

    allowed_periods = (

        "ANNUAL",

        "SEASONAL",

        "CALENDAR_MONTH",

        "SEASONAL_MK",
    )

    if (
        period_type is not None
        and period_type not in allowed_periods
    ):

        raise ValueError(
            "Invalid period type"
        )

    frame = read_dataset(
        "analysis"
    )

    if indicator:

        frame = frame[
            frame["indicator"].eq(
                indicator
            )
        ]

    if period_type:

        frame = frame[
            frame["period_type"].eq(
                period_type
            )
        ]

    if significant_only:

        frame = frame[
            frame["p_value_fdr"].le(ALPHA)
        ]

    return {

        "start_year": START_YEAR,

        "end_year": END_YEAR,

        "alpha": ALPHA,

        "fdr_method": "BENJAMINI_HOCHBERG",

        "total_records": len(frame),

        "records": to_records(frame),

        "note": (
            "Kết quả xu hướng được tính cho "
            "toàn bộ giai đoạn 2010-2025. "
            "FDR được hiệu chỉnh trên toàn bộ "
            "nhóm kiểm định ban đầu."
        ),
    }


def get_quality_data(
    start_year=2010,
    end_year=2025,
):

    frame = filter_years(
        read_dataset("monthly"),
        start_year,
        end_year,
    )

    columns = [

        "year",

        "month",

        "period",

        "temperature_valid",

        "rainfall_valid",

        "soil_moisture_valid",

        "ndvi_valid",

        "lst_valid",

        "tvdi_valid",

        "ndvi_coverage_percent",

        "lst_coverage_percent",

        "joint_coverage_percent",

        "tvdi_coverage_percent",

        "tvdi_status",
    ]

    available = [

        column

        for column in columns

        if column in frame.columns
    ]

    return {

        "start_year": start_year,

        "end_year": end_year,

        "total_records": len(frame),

        "records": to_records(
            frame[available]
        ),
    }


def get_charts():

    charts = []

    for filename in sorted(
        CHART_FILES
    ):

        path = CHART_DIR / filename

        if not path.is_file():

            continue

        charts.append({

            "filename": filename,

            "url": (
                "/api/research/trends/charts/"
                + filename
            ),

            "size_bytes": path.stat().st_size,
        })

    return charts


def get_chart_file(filename):

    if filename not in CHART_FILES:

        raise ValueError(
            "Invalid chart filename"
        )

    path = CHART_DIR / filename

    if not path.is_file():

        raise FileNotFoundError(
            filename
        )

    return path


def get_methodology():

    return {

        "study_period": "2010-2025",

        "temporal_resolution": "MONTHLY",

        "aoi": (
            "Quảng Trị trước sáp nhập năm 2025"
        ),

        "indicators": INDICATORS,

        "seasons": {

            "DRY": {

                "name": "Mùa khô",

                "months": list(range(1, 9)),
            },

            "RAINY": {

                "name": "Mùa mưa",

                "months": list(range(9, 13)),
            },
        },

        "quality_control": {

            "minimum_coverage_percent": 50,

            "missing_data_interpolation": False,

            "annual_complete_months": 12,

            "minimum_observations": 8,

            "minimum_seasonal_groups": 3,
        },

        "tvdi": {

            "configuration_id": "C05_S01",

            "ndvi_bins": 20,

            "wet_percentile": 5,

            "dry_percentile": 95,

            "native_scale_m": 926.625433,

            "reference_method": (
                "CALENDAR_MONTH_FIXED_EDGES"
            ),

            "severe_drought_threshold": 0.8,

            "validation_status": "PRELIMINARY",
        },

        "statistical_methods": {

            "trend_test": "MANN_KENDALL",

            "slope_estimator": "SEN_SLOPE",

            "seasonal_test": (
                "SEASONAL_MANN_KENDALL"
            ),

            "alpha": ALPHA,

            "confidence_level": 0.95,

            "fdr_method": "BENJAMINI_HOCHBERG",

            "autocorrelation_warning_threshold": 0.3,

            "autocorrelation_adjusted": False,

            "seasonal_dependence_adjusted": False,
        },

        "limitations": [

            "Phân mùa và ngưỡng chất lượng "
            "được lựa chọn sơ bộ.",

            "Một số tháng không đủ dữ liệu "
            "để tính TVDI.",

            "Chưa hiệu chỉnh phương sai kiểm định "
            "do tự tương quan.",

            "Chưa hiệu chỉnh phụ thuộc giữa "
            "các nhóm tháng.",

            "Chưa xác nhận độc lập toàn bộ "
            "kết quả TVDI.",
        ],
    }
