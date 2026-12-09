
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = (
    ROOT / "data" / "tvdi" / "sensitivity"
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
        "dry_r2",
    ),
    (
        "wet_r2",
        "Hệ số R² cạnh ướt",
        "wet_r2",
    ),
    (
        "dry_rmse",
        "RMSE cạnh khô (°C)",
        "dry_rmse",
    ),
    (
        "wet_rmse",
        "RMSE cạnh ướt (°C)",
        "wet_rmse",
    ),
    (
        "mean_tvdi",
        "TVDI trung bình trên mẫu hợp lệ",
        "mean_tvdi",
    ),
    (
        "clipped_sample_percent",
        "Tỷ lệ mẫu bị giới hạn TVDI (%)",
        "clipped_percent",
    ),
    (
        "mae_difference",
        "MAE TVDI so với cấu hình C05",
        "baseline_mae",
    ),
    (
        "common_sample_percent",
        "Tỷ lệ mẫu chung với C05 (%)",
        "common_samples",
    ),
]


def generate_chart(
    dataframe,
    metric,
    title,
    filename,
):
    configurations = [
        f"C{index:02d}"
        for index in range(1, 13)
    ]

    periods = sorted(
        dataframe["period"].unique()
    )

    fig, ax = plt.subplots(
        figsize=(13, 7)
    )

    x = np.arange(
        len(configurations)
    )

    for period in periods:

        subset = dataframe[
            dataframe["period"] == period
        ].copy()

        subset = subset.set_index(
            "config_id"
        ).reindex(configurations)

        values = pd.to_numeric(
            subset[metric],
            errors="coerce",
        )

        ax.plot(
            x,
            values.to_numpy(dtype=float),
            marker="o",
            linewidth=1.8,
            markersize=5,
            label=period,
        )

    ax.axvline(
        4,
        linestyle="--",
        color="#64748b",
        alpha=0.7,
        label="C05 - Cấu hình gốc",
    )

    ax.set_xticks(x)

    ax.set_xticklabels(
        configurations
    )

    ax.set_title(
        title,
        fontsize=15,
        fontweight="bold",
        pad=15,
    )

    ax.set_xlabel(
        "Cấu hình tham số TVDI"
    )

    ax.set_ylabel(title)

    if metric in (
        "dry_r2",
        "wet_r2",
        "mean_tvdi",
    ):
        ax.set_ylim(0, 1.05)

    if metric in (
        "clipped_sample_percent",
        "common_sample_percent",
    ):
        ax.set_ylim(0, 105)

    ax.grid(
        True,
        linestyle="--",
        alpha=0.25,
    )

    ax.legend(
        loc="best"
    )

    fig.text(
        0.5,
        0.025,
        "Nguồn: Dữ liệu MODIS thực tế từ GEE. "
        "Giá trị thiếu được để trống.\n"
        "Kết quả trên mẫu, chưa phải kiểm chứng "
        "độ chính xác hạn hán độc lập.",
        ha="center",
        fontsize=9,
    )

    fig.tight_layout(
        rect=[0, 0.08, 1, 1]
    )

    output = CHART_DIR / (
        f"sensitivity_{filename}.png"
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
        "tvdi_sensitivity_all.csv"
    )

    dataframe = pd.read_csv(
        source
    )

    count = 0

    for metric, title, filename in METRICS:

        generate_chart(
            dataframe,
            metric,
            title,
            filename,
        )

        count += 1

    print("=" * 70)
    print("CHARTS_CREATED:", count)
    print("ALL_TASKS: SUCCESS")


if __name__ == "__main__":
    main()
