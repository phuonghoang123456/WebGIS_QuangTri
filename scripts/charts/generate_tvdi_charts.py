
import json

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np


ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT / "data" / "tvdi"

CHART_DIR = DATA_DIR / "charts"

CHART_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

plt.rcParams["font.family"] = "DejaVu Sans"


def format_metric(value, digits=4):
    if value is None:
        return "N/A"

    return f"{value:.{digits}f}"


def generate_scatter_chart(year, month):
    period = f"{year}_{month:02d}"

    sample_file = DATA_DIR / (
        f"ndvi_lst_samples_{period}.csv"
    )

    regression_file = DATA_DIR / (
        f"tvdi_regression_{period}.json"
    )

    if not sample_file.is_file():
        raise FileNotFoundError(sample_file)

    if not regression_file.is_file():
        raise FileNotFoundError(regression_file)

    samples = pd.read_csv(sample_file)

    with regression_file.open(
        "r",
        encoding="utf-8",
    ) as file:
        result = json.load(file)

    sampling = result["sampling"]
    regression = result["regression"]

    coverage = sampling[
        "joint_coverage_percent"
    ]

    sample_count = sampling["sample_count"]

    if samples.empty:
        print(
            "SKIPPED:",
            period,
            "- No valid samples",
        )

        return "SKIPPED"

    if regression.get("status") not in (
        "SUCCESS",
        "FIT_WARNING",
    ):
        print(
            "SKIPPED:",
            period,
            "-",
            regression.get("status"),
        )

        return "SKIPPED"

    dry = regression["dry_edge"]
    wet = regression["wet_edge"]

    valid_bins = [
        row
        for row in regression["bins"]
        if row["valid"]
    ]

    fig, ax = plt.subplots(
        figsize=(11, 8)
    )

    ax.scatter(
        samples["ndvi"],
        samples["lst"],
        s=12,
        alpha=0.25,
        color="#64748b",
        edgecolors="none",
        label="Cặp điểm ảnh NDVI–LST",
    )

    x = np.linspace(
        regression["fitted_ndvi_min"],
        regression["fitted_ndvi_max"],
        200,
    )

    dry_line = (
        dry["intercept"]
        + dry["slope"] * x
    )

    wet_line = (
        wet["intercept"]
        + wet["slope"] * x
    )

    ax.fill_between(
        x,
        wet_line,
        dry_line,
        color="#f59e0b",
        alpha=0.08,
        label="Miền giữa hai cạnh",
    )

    ax.plot(
        x,
        dry_line,
        color="#dc2626",
        linewidth=2.5,
        label="Cạnh khô",
    )

    ax.plot(
        x,
        wet_line,
        color="#2563eb",
        linewidth=2.5,
        label="Cạnh ướt",
    )

    ax.scatter(
        [
            row["ndvi_center"]
            for row in valid_bins
        ],
        [
            row["dry_lst"]
            for row in valid_bins
        ],
        color="#dc2626",
        marker="^",
        s=55,
        zorder=5,
        label=(
            f'Phân vị '
            f'{regression["dry_percentile"]}%'
        ),
    )

    ax.scatter(
        [
            row["ndvi_center"]
            for row in valid_bins
        ],
        [
            row["wet_lst"]
            for row in valid_bins
        ],
        color="#2563eb",
        marker="v",
        s=55,
        zorder=5,
        label=(
            f'Phân vị '
            f'{regression["wet_percentile"]}%'
        ),
    )

    equation_text = (
        "Cạnh khô:\n"
        f'LST = {dry["intercept"]:.4f} '
        f'{dry["slope"]:+.4f} × NDVI\n'
        f'R² = {format_metric(dry["r2"])}\n'
        f'RMSE = {dry["rmse"]:.4f} °C\n\n'
        "Cạnh ướt:\n"
        f'LST = {wet["intercept"]:.4f} '
        f'{wet["slope"]:+.4f} × NDVI\n'
        f'R² = {format_metric(wet["r2"])}\n'
        f'RMSE = {wet["rmse"]:.4f} °C\n\n'
        f"Số mẫu: {sample_count:,}\n"
        f'Nhóm hợp lệ: '
        f'{regression["valid_bin_count"]}/'
        f'{regression["bin_count"]}\n'
        f"Bao phủ: {coverage:.2f}%"
    )

    ax.text(
        0.02,
        0.98,
        equation_text,
        transform=ax.transAxes,
        fontsize=10,
        verticalalignment="top",
        bbox={
            "boxstyle": "round",
            "facecolor": "white",
            "edgecolor": "#cbd5e1",
            "alpha": 0.93,
        },
    )

    ax.set_title(
        f"Không gian NDVI–LST tỉnh Quảng Trị\n"
        f"Tháng {month:02d}/{year}",
        fontsize=16,
        fontweight="bold",
        pad=18,
    )

    ax.set_xlabel(
        "Chỉ số NDVI",
        fontsize=12,
    )

    ax.set_ylabel(
        "Nhiệt độ bề mặt đất LST (°C)",
        fontsize=12,
    )

    ax.set_xlim(0.1, 1.0)

    ax.grid(
        True,
        linestyle="--",
        alpha=0.25,
    )

    ax.legend(
        loc="upper right",
        fontsize=9,
    )

    notes = [
        "Nguồn: MODIS MOD13Q1 và MOD11A2",
        "Độ phân giải đồng bộ: "
        f'{sampling["scale_m"]:.2f} m',
        "Phạm vi: Quảng Trị trước sáp nhập",
    ]

    if coverage < 50:
        notes.append(
            "CẢNH BÁO: Độ bao phủ dưới 50%, "
            "không đại diện đầy đủ cho toàn tỉnh."
        )

    if regression.get("warnings"):
        notes.append(
            "CẢNH BÁO: Hồi quy cần được xem xét."
        )

    fig.text(
        0.5,
        0.025,
        "\n".join(notes),
        ha="center",
        fontsize=9,
        color=(
            "#b91c1c"
            if coverage < 50
            else "#475569"
        ),
    )

    fig.tight_layout(
        rect=[0, 0.12, 1, 1]
    )

    output_file = CHART_DIR / (
        f"ndvi_lst_scatter_{period}.png"
    )

    fig.savefig(
        output_file,
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(fig)

    print("PERIOD:", period)
    print("SAMPLE_COUNT:", sample_count)
    print("COVERAGE:", f"{coverage:.2f}%")
    print("CHART_FILE:", output_file)
    print("RESULT: SUCCESS")

    return "SUCCESS"


def main():
    print("=" * 70)
    print("WEBGIS QUANG TRI")
    print("NDVI-LST SCATTER CHART GENERATOR")
    print("=" * 70)

    periods = [
        (2010, 2),
        (2010, 7),
        (2010, 6),
        (2010, 11),
        (2022, 10),
        (2025, 6),
    ]

    success = 0
    skipped = 0
    failed = 0

    for year, month in periods:
        print("\n" + "=" * 70)

        try:
            status = generate_scatter_chart(
                year,
                month,
            )

            if status == "SUCCESS":
                success += 1

            else:
                skipped += 1

        except Exception as error:
            failed += 1

            print("RESULT: FAILED")
            print("ERROR:", repr(error))

    print("\n" + "=" * 70)
    print("TOTAL_PERIODS:", len(periods))
    print("CHARTS_CREATED:", success)
    print("SKIPPED:", skipped)
    print("FAILED:", failed)

    if failed == 0:
        print("ALL_TASKS: SUCCESS")

    else:
        print("ALL_TASKS: FAILED")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
