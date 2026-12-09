
"""
Default configuration for MODIS-based TVDI analysis.

Selected from preliminary sensitivity experiments
on four monthly periods.

The configuration is not independently validated.
"""

TVDI_CONFIG = {
    "configuration_id": "C05_S01",

    "ndvi_dataset": "MODIS/061/MOD13Q1",
    "lst_dataset": "MODIS/061/MOD11A2",

    "start_year": 2010,
    "end_year": 2025,

    "temporal_resolution": "monthly",

    "spatial_resolution": "native_mod11a2",

    "nominal_scale_m": 926.6254331387497,

    "ndvi_min": 0.1,
    "ndvi_max": 1.0,

    "bin_count": 20,

    "wet_percentile": 5,
    "dry_percentile": 95,

    "minimum_samples": 300,

    "minimum_samples_per_bin": 30,

    "minimum_valid_bins": 6,

    "minimum_temperature_gap": 1.0,

    "minimum_joint_coverage_percent": 50.0,

    "minimum_ndvi_cell_coverage": 0.5,

    "severe_drought_threshold": 0.8,

    "aoi": "Quang Tri before 2025 merger",

    "validation_status": "PRELIMINARY",

    "comparison_configuration": "C08_S01",
}


def get_tvdi_config():
    return TVDI_CONFIG.copy()


def get_regression_parameters():
    return {
        "bin_count": TVDI_CONFIG["bin_count"],

        "wet_percentile": (
            TVDI_CONFIG["wet_percentile"]
        ),

        "dry_percentile": (
            TVDI_CONFIG["dry_percentile"]
        ),
    }
