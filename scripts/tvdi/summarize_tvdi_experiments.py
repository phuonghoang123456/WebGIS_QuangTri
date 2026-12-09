from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "tvdi"

SENSITIVITY_FILE = (
    DATA_DIR
    / "sensitivity"
    / "tvdi_sensitivity_all.csv"
)

RESOLUTION_FILE = (
    DATA_DIR
    / "resolution"
    / "tvdi_resolution_all.csv"
)

OUTPUT_DIR = DATA_DIR / "evaluation"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


def summarize_parameters():
    df = pd.read_csv(SENSITIVITY_FILE)

    assert len(df) == 48
    assert not df.duplicated(
        ["period", "config_id"]
    ).any()

    print("\n" + "=" * 90)
    print("PARAMETER SENSITIVITY SUMMARY")
    print("=" * 90)

    status_table = pd.crosstab(
        df["config_id"],
        df["status"],
    )

    print("\nCONFIGURATION STATUS:")
    print(status_table.to_string())

    df["usable"] = (
        df["status"].isin(
            ["SUCCESS", "FIT_WARNING"]
        )
        & df["mean_tvdi"].notna()
    )

    df["gap_pass"] = (
        df["minimum_temperature_gap"] >= 1.0
    ) & df["usable"]

    summary = df.groupby(
        [
            "config_id",
            "bin_count",
            "wet_percentile",
            "dry_percentile",
        ]
    ).agg(
        tested_periods=("period", "count"),
        usable_periods=("usable", "sum"),
        gap_pass_periods=("gap_pass", "sum"),
        mean_valid_bins=("valid_bin_count", "mean"),
        dry_r2=("dry_r2", "mean"),
        wet_r2=("wet_r2", "mean"),
        dry_rmse=("dry_rmse", "mean"),
        wet_rmse=("wet_rmse", "mean"),
        valid_sample_percent=(
            "valid_tvdi_sample_percent", "mean"
        ),
        clipped_percent=(
            "clipped_sample_percent", "mean"
        ),
        common_sample_percent=(
            "common_sample_percent", "mean"
        ),
        baseline_mae=("mae_difference", "mean"),
    ).reset_index()

    print("\nPARAMETER METRICS:")
    print(
        summary.round(4).to_string(
            index=False
        )
    )

    print("\nDETAILED PERIOD RESULTS:")

    columns = [
        "period",
        "config_id",
        "status",
        "valid_bin_count",
        "dry_r2",
        "wet_r2",
        "mean_tvdi",
        "valid_tvdi_sample_percent",
        "clipped_sample_percent",
    ]

    print(
        df[columns].round(4).to_string(
            index=False
        )
    )

    output = (
        OUTPUT_DIR
        / "parameter_evaluation.csv"
    )

    summary.to_csv(
        output,
        index=False,
        encoding="utf-8-sig",
    )

    print("\nOUTPUT_FILE:", output)


def summarize_resolution():
    df = pd.read_csv(RESOLUTION_FILE)

    assert len(df) == 16
    assert not df.duplicated(
        ["period", "config_id"]
    ).any()

    print("\n" + "=" * 90)
    print("SPATIAL RESOLUTION SUMMARY")
    print("=" * 90)

    print("\nRESOLUTION STATUS:")

    print(
        pd.crosstab(
            df["config_id"],
            df["status"],
        ).to_string()
    )

    df["usable"] = df["tvdi_mean"].notna()

    summary = df.groupby(
        "config_id"
    ).agg(
        scale_m=("actual_scale_m", "mean"),
        tested_periods=("period", "count"),
        usable_periods=("usable", "sum"),
        mean_samples=("sample_count", "mean"),
        mean_valid_bins=("valid_bin_count", "mean"),
        dry_r2=("dry_r2", "mean"),
        wet_r2=("wet_r2", "mean"),
        dry_rmse=("dry_rmse", "mean"),
        wet_rmse=("wet_rmse", "mean"),
        joint_coverage=(
            "joint_coverage_percent", "mean"
        ),
        tvdi_coverage=(
            "tvdi_coverage_percent", "mean"
        ),
        mean_tvdi=("tvdi_mean", "mean"),
        clipped_percent=(
            "clipped_area_percent", "mean"
        ),
        severe_area_km2=(
            "severe_drought_area_km2", "mean"
        ),
    ).reset_index()

    print("\nRESOLUTION METRICS:")

    print(
        summary.round(4).to_string(
            index=False
        )
    )

    print("\nDETAILED PERIOD RESULTS:")

    columns = [
        "period",
        "config_id",
        "actual_scale_m",
        "status",
        "sample_count",
        "valid_bin_count",
        "tvdi_mean",
        "tvdi_coverage_percent",
        "severe_drought_area_km2",
        "delta_tvdi_mean",
    ]

    print(
        df[columns].round(4).to_string(
            index=False
        )
    )

    output = (
        OUTPUT_DIR
        / "resolution_evaluation.csv"
    )

    summary.to_csv(
        output,
        index=False,
        encoding="utf-8-sig",
    )

    print("\nOUTPUT_FILE:", output)


def main():
    print("=" * 90)
    print("WEBGIS QUANG TRI")
    print("TVDI EXPERIMENT EVALUATION")
    print("=" * 90)

    summarize_parameters()
    summarize_resolution()

    print("\n" + "=" * 90)
    print("PARAMETER_EXPERIMENTS: 48")
    print("RESOLUTION_EXPERIMENTS: 16")
    print("TOTAL_EXPERIMENTS: 64")
    print("ALL_TASKS: SUCCESS")


if __name__ == "__main__":
    main()