
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = (
    ROOT / "data" / "tvdi" / "resolution"
)

CHART_DIR = DATA_DIR / "charts"

CHART_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

plt.rcParams["font.family"] = "DejaVu Sans"


METRICS = [
    (
        "dry_r2",
        "Hệ số R² cạnh khô",
    ),
    (
        "wet_r2",
        "Hệ số R² cạnh ướt",
    ),
    (
        "dry_rmse",
        "RMSE cạnh khô (°C)",
    ),
    (
        "wet_rmse",
        "RMSE cạnh ướt (°C)",
    ),
    (
        "sample_count",
        "Số lượng mẫu NDVI–LST",
    ),
    (
        "tvdi_mean",
        "TVDI trung bình",
    ),
    (
        "tvdi_coverage_percent",
        "Độ bao phủ TVDI (%)",
    ),
    (
        "severe_drought_area_km2",
        "Diện tích hạn nghiêm trọng (km²)",
    ),
    (
        "clipped_area_percent",
        "Tỷ lệ diện tích TVDI bị giới hạn (%)",
    ),
    (
        "delta_tvdi_mean",
        "Chênh lệch TVDI so với lưới gốc",
    ),
]


def generate_chart(dataframe, metric, title):
    fig, ax = plt.subplots(
        figsize=(11, 7)
    )

    periods = sorted(
        dataframe["period"].unique()
    )

    for period in periods:

        subset = dataframe[
            dataframe["period"] == period
        ].sort_values("actual_scale_m")

        values = pd.to_numeric(
            subset[metric],
            errors="coerce",
        )

        ax.plot(
            subset["actual_scale_m"],
            values,
            marker="o",
            linewidth=2,
            markersize=6,
            label=period,
        )

    ax.set_title(
        title,
        fontsize=15,
        fontweight="bold",
        pad=15,
    )

    ax.set_xlabel(
        "Độ phân giải không gian (m)"
    )

    ax.set_ylabel(title)

    ax.set_xticks([
        926.6254,
        1000,
        1500,
        2000,
    ])

    ax.set_xticklabels([
        "926,63",
        "1.000",
        "1.500",
        "2.000",
    ], rotation=25)

    if metric in (
        "dry_r2",
        "wet_r2",
        "tvdi_mean",
    ):
        ax.set_ylim(0, 1.05)

    if metric in (
        "tvdi_coverage_percent",
        "clipped_area_percent",
    ):
        ax.set_ylim(0, 105)

    if metric == "delta_tvdi_mean":

        ax.axhline(
            0,
            linestyle="--",
            color="gray",
        )

    ax.grid(
        True,
        linestyle="--",
        alpha=0.25,
    )

    ax.legend()

    fig.text(
        0.5,
        0.025,
        "Nguồn: MODIS MOD13Q1 và MOD11A2 từ GEE.\n"
        "Kết quả có thể chịu ảnh hưởng của miền "
        "điểm ảnh hợp lệ khác nhau giữa các lưới.",
        ha="center",
        fontsize=9,
    )

    fig.tight_layout(
        rect=[0, 0.08, 1, 1]
    )

    output = CHART_DIR / (
        f"resolution_{metric}.png"
    )

    fig.savefig(
        output,
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(fig)

    print("CHART_CREATED:", output)


def main():
    source = DATA_DIR / (
        "tvdi_resolution_all.csv"
    )

    dataframe = pd.read_csv(source)

    if len(dataframe) != 16:
        raise ValueError(
            "Expected 16 experiment results"
        )

    count = 0

    for metric, title in METRICS:

        generate_chart(
            dataframe,
            metric,
            title,
        )

        count += 1

    print("=" * 70)

    print("CHARTS_CREATED:", count)

    print("ALL_TASKS: SUCCESS")


if __name__ == "__main__":
    main()
