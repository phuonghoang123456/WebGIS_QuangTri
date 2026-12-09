
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

TREND_DIR = ROOT / "data" / "trends"

OUTPUT_DIR = TREND_DIR / "charts"

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)

MONTHLY_FILE = (
    TREND_DIR
    / "monthly"
    / "monthly_timeseries_complete_2010_2025.csv"
)

ANNUAL_FILE = (
    TREND_DIR
    / "annual"
    / "annual_statistics_2010_2025.csv"
)

SEASONAL_FILE = (
    TREND_DIR
    / "seasonal"
    / "seasonal_statistics_2010_2025.csv"
)

RESULT_FILE = (
    TREND_DIR
    / "results"
    / "corrected_trends_2010_2025.csv"
)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.titlesize": 14,
    "axes.labelsize": 11,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

INDICATORS = {

    "temperature": {
        "name": "Nhiệt độ không khí",
        "column": "temperature_c_analysis",
        "raw_column": "temperature_c",
        "unit": "°C",
        "color": "#dc2626",
    },

    "rainfall": {
        "name": "Lượng mưa",
        "column": "rainfall_mm_analysis",
        "raw_column": "rainfall_mm",
        "unit": "mm",
        "color": "#2563eb",
    },

    "soil_moisture": {
        "name": "Độ ẩm đất",
        "column": "soil_moisture_analysis",
        "raw_column": "soil_moisture",
        "unit": "m³/m³",
        "color": "#0891b2",
    },

    "ndvi": {
        "name": "Chỉ số NDVI",
        "column": "ndvi_mean_analysis",
        "raw_column": "ndvi_mean",
        "unit": "NDVI",
        "color": "#16a34a",
    },

    "lst": {
        "name": "Nhiệt độ bề mặt đất",
        "column": "lst_mean_analysis",
        "raw_column": "lst_mean",
        "unit": "°C",
        "color": "#ea580c",
    },

    "tvdi": {
        "name": "Chỉ số TVDI",
        "column": "tvdi_mean_analysis",
        "raw_column": "tvdi_mean",
        "unit": "TVDI",
        "color": "#9333ea",
    },
}


def load_data():

    for path in (
        MONTHLY_FILE,
        ANNUAL_FILE,
        SEASONAL_FILE,
        RESULT_FILE,
    ):

        if not path.is_file():

            raise FileNotFoundError(
                path
            )

    monthly = pd.read_csv(
        MONTHLY_FILE
    )

    annual = pd.read_csv(
        ANNUAL_FILE
    )

    seasonal = pd.read_csv(
        SEASONAL_FILE
    )

    results = pd.read_csv(
        RESULT_FILE
    )

    monthly["date"] = pd.to_datetime({
        "year": monthly["year"],
        "month": monthly["month"],
        "day": 1,
    })

    monthly = monthly.sort_values(
        ["year", "month"]
    )

    return (
        monthly,
        annual,
        seasonal,
        results,
    )


def save_chart(fig, filename):

    path = OUTPUT_DIR / filename

    fig.tight_layout()

    fig.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(fig)

    print(
        "CREATED:",
        path.name,
    )


def create_monthly_chart(
    monthly,
    indicator,
    config,
):

    fig, ax = plt.subplots(
        figsize=(14, 5.5)
    )

    values = monthly[
        config["column"]
    ]

    raw = monthly[
        config["raw_column"]
    ]

    valid = values.notna()

    excluded = (
        raw.notna()
        & values.isna()
    )

    if indicator == "rainfall":

        ax.bar(
            monthly["date"],
            values,
            width=22,
            color=config["color"],
            alpha=0.8,
            label="Dữ liệu hợp lệ",
        )

    else:

        ax.plot(
            monthly["date"],
            values,
            color=config["color"],
            linewidth=1.3,
            marker="o",
            markersize=2.8,
            label="Dữ liệu hợp lệ",
        )

    if excluded.any():

        ax.scatter(
            monthly.loc[
                excluded,
                "date",
            ],

            raw[excluded],

            color="#94a3b8",

            marker="x",

            s=15,

            alpha=0.65,

            label="Không đạt chất lượng",
        )

    count = int(valid.sum())

    ax.set_title(
        f"{config['name']} tại Quảng Trị "
        f"giai đoạn 2010–2025\n"
        f"Dữ liệu hợp lệ: {count}/192 tháng"
    )

    ax.set_xlabel("Thời gian")

    ax.set_ylabel(
        config["unit"]
    )

    if indicator == "tvdi":

        ax.set_ylim(
            -0.05,
            1.05,
        )

        ax.axhline(
            0.8,
            color="#dc2626",
            linestyle="--",
            linewidth=1,
            label="Ngưỡng TVDI 0,8",
        )

    ax.grid(
        alpha=0.2
    )

    ax.legend(
        loc="best"
    )

    save_chart(
        fig,
        f"monthly_{indicator}.png",
    )


def create_annual_chart(
    annual,
    results,
    indicator,
    config,
):

    selected = annual[
        annual["indicator"].eq(
            indicator
        )
    ].sort_values("year")

    trend = results[

        results["indicator"].eq(
            indicator
        )

        & results["period_type"].eq(
            "ANNUAL"
        )
    ]

    fig, ax = plt.subplots(
        figsize=(12, 6)
    )

    valid = selected[
        "analysis_value"
    ].notna()

    incomplete = (

        selected["observed_value"].notna()

        & selected["analysis_value"].isna()
    )

    if valid.any():

        ax.plot(
            selected["year"],

            selected["analysis_value"],

            color=config["color"],

            marker="o",

            linewidth=1.8,

            label="Năm đủ dữ liệu",
        )

    if incomplete.any():

        ax.scatter(
            selected.loc[
                incomplete,
                "year",
            ],

            selected.loc[
                incomplete,
                "observed_value",
            ],

            color="#94a3b8",

            marker="x",

            s=55,

            label="Thống kê năm chưa đầy đủ",
        )

    note = (
        "Không đủ dữ liệu "
        "để kiểm định xu hướng năm"
    )

    if not trend.empty:

        row = trend.iloc[0]

        slope = row.get(
            "sen_slope"
        )

        intercept = row.get(
            "intercept"
        )

        if (
            pd.notna(slope)
            and pd.notna(intercept)
            and valid.any()
        ):

            years = selected.loc[
                valid,
                "year",
            ].to_numpy()

            x = np.arange(
                years.min(),
                years.max() + 1,
            )

            y = (
                intercept
                + slope * x
            )

            ax.plot(
                x,
                y,
                color="#dc2626",
                linestyle="--",
                linewidth=2,
                label="Sen's Slope",
            )

            p_value = row.get(
                "p_value"
            )

            p_fdr = row.get(
                "p_value_fdr"
            )

            note = (
                f"Sen's Slope: {slope:.6f}/năm\n"
                f"p = {p_value:.4f}\n"
                f"p-FDR = {p_fdr:.4f}"
            )

            if row.get(
                "interpretation_status"
            ) == "AUTOCORRELATION_WARNING":

                note += (
                    "\nCảnh báo tự tương quan"
                )

    ax.text(
        0.02,
        0.98,
        note,
        transform=ax.transAxes,
        verticalalignment="top",
        fontsize=10,
        bbox={
            "facecolor": "white",
            "edgecolor": "#cbd5e1",
            "alpha": 0.9,
        },
    )

    ax.set_title(
        f"Thống kê và xu hướng năm – "
        f"{config['name']}"
    )

    ax.set_xlabel("Năm")

    ax.set_ylabel(
        config["unit"]
    )

    ax.set_xticks(
        range(2010, 2026)
    )

    ax.tick_params(
        axis="x",
        rotation=45,
    )

    ax.grid(
        alpha=0.2
    )

    handles, labels = (
        ax.get_legend_handles_labels()
    )

    if handles:

        ax.legend(
            loc="best"
        )

    save_chart(
        fig,
        f"annual_{indicator}.png",
    )


def create_seasonal_chart(
    seasonal,
    indicator,
    config,
):

    selected = seasonal[
        seasonal["indicator"].eq(
            indicator
        )
    ]

    fig, ax = plt.subplots(
        figsize=(13, 6)
    )

    seasons = {

        "DRY": {
            "name": "Mùa khô (T1–T8)",
            "color": "#ea580c",
        },

        "RAINY": {
            "name": "Mùa mưa (T9–T12)",
            "color": "#2563eb",
        },
    }

    for season_id, season in seasons.items():

        rows = selected[
            selected["season"].eq(
                season_id
            )
        ].sort_values("year")

        ax.plot(
            rows["year"],
            rows["analysis_value"],
            color=season["color"],
            marker="o",
            linewidth=1.8,
            label=season["name"],
        )

        incomplete = (

            rows["observed_value"].notna()

            & rows["analysis_value"].isna()
        )

        if incomplete.any():

            ax.scatter(
                rows.loc[
                    incomplete,
                    "year",
                ],

                rows.loc[
                    incomplete,
                    "observed_value",
                ],

                color=season["color"],

                marker="x",

                alpha=0.45,

                label=(
                    season["name"]
                    + " – chưa đầy đủ"
                ),
            )

    ax.set_title(
        f"Thống kê theo mùa – "
        f"{config['name']}"
    )

    ax.set_xlabel("Năm")

    ax.set_ylabel(
        config["unit"]
    )

    ax.set_xticks(
        range(2010, 2026)
    )

    ax.tick_params(
        axis="x",
        rotation=45,
    )

    ax.grid(
        alpha=0.2
    )

    ax.legend(
        loc="best"
    )

    save_chart(
        fig,
        f"seasonal_{indicator}.png",
    )


def create_quality_heatmap(monthly):

    fig, axes = plt.subplots(
        3,
        1,
        figsize=(13, 12),
    )

    cmap = ListedColormap([
        "#e2e8f0",
        "#16a34a",
    ])

    indicators = [
        "ndvi",
        "lst",
        "tvdi",
    ]

    for ax, indicator in zip(
        axes,
        indicators,
    ):

        config = INDICATORS[
            indicator
        ]

        frame = monthly.copy()

        frame["valid"] = (
            frame[
                config["column"]
            ].notna().astype(int)
        )

        matrix = frame.pivot(
            index="year",
            columns="month",
            values="valid",
        ).reindex(
            index=range(2010, 2026),
            columns=range(1, 13),
        )

        ax.imshow(
            matrix.to_numpy(),
            cmap=cmap,
            vmin=0,
            vmax=1,
            aspect="auto",
        )

        ax.set_title(
            config["name"]
        )

        ax.set_xticks(
            range(12)
        )

        ax.set_xticklabels(
            [
                f"T{month}"
                for month in range(1, 13)
            ]
        )

        ax.set_yticks(
            range(16)
        )

        ax.set_yticklabels(
            range(2010, 2026)
        )

    fig.legend(
        handles=[

            Patch(
                color="#16a34a",
                label="Hợp lệ",
            ),

            Patch(
                color="#e2e8f0",
                label="Không đủ điều kiện",
            ),
        ],

        loc="upper right",
    )

    save_chart(
        fig,
        "data_quality_heatmap.png",
    )


def create_fdr_chart(results):

    evaluated = results[
        results["p_value_fdr"].notna()
    ]

    original = int(
        evaluated["p_value"].le(
            0.05
        ).sum()
    )

    corrected = int(
        evaluated["p_value_fdr"].le(
            0.05
        ).sum()
    )

    fig, ax = plt.subplots(
        figsize=(8, 5.5)
    )

    bars = ax.bar(

        [
            "Trước hiệu chỉnh",
            "Sau hiệu chỉnh FDR",
        ],

        [
            original,
            corrected,
        ],

        color=[
            "#2563eb",
            "#16a34a",
        ],

        width=0.5,
    )

    for bar in bars:

        height = bar.get_height()

        ax.text(

            bar.get_x()
            + bar.get_width() / 2,

            height + 0.1,

            str(int(height)),

            ha="center",

            fontweight="bold",
        )

    ax.set_ylim(
        0,
        max(original, corrected, 1) + 2,
    )

    ax.set_title(
        "So sánh kết quả kiểm định "
        "trước và sau FDR"
    )

    ax.set_ylabel(
        "Số trường hợp có ý nghĩa thống kê"
    )

    ax.grid(
        axis="y",
        alpha=0.2,
    )

    save_chart(
        fig,
        "fdr_comparison.png",
    )


def create_monthly_trend_heatmap(
    results,
):

    selected = results[
        results["period_type"].eq(
            "CALENDAR_MONTH"
        )
    ]

    indicators = list(
        INDICATORS.keys()
    )

    matrix = np.full(
        (len(indicators), 12),
        np.nan,
    )

    labels = {}

    for i, indicator in enumerate(
        indicators
    ):

        rows = selected[
            selected["indicator"].eq(
                indicator
            )
        ]

        for _, row in rows.iterrows():

            month = int(
                row["month"]
            )

            slope = row.get(
                "sen_slope"
            )

            p_fdr = row.get(
                "p_value_fdr"
            )

            if pd.isna(slope):

                continue

            matrix[i, month - 1] = (
                np.sign(slope)
            )

            text = (
                f"{slope:+.4f}"
            )

            if (
                pd.notna(p_fdr)
                and p_fdr <= 0.05
            ):

                text += "*"

            labels[
                (i, month - 1)
            ] = text

    cmap = ListedColormap([
        "#93c5fd",
        "#f8fafc",
        "#fdba74",
    ])

    cmap.set_bad(
        "#d1d5db"
    )

    fig, ax = plt.subplots(
        figsize=(16, 6)
    )

    ax.imshow(
        np.ma.masked_invalid(matrix),
        cmap=cmap,
        vmin=-1,
        vmax=1,
        aspect="auto",
    )

    for (i, j), text in labels.items():

        ax.text(
            j,
            i,
            text,
            ha="center",
            va="center",
            fontsize=8,
        )

    ax.set_xticks(
        range(12)
    )

    ax.set_xticklabels([
        f"T{month}"
        for month in range(1, 13)
    ])

    ax.set_yticks(
        range(len(indicators))
    )

    ax.set_yticklabels([
        INDICATORS[key]["name"]
        for key in indicators
    ])

    ax.set_title(
        "Chiều biến đổi Sen's Slope theo tháng\n"
        "* Có ý nghĩa sau FDR; "
        "ô xám: không đủ dữ liệu"
    )

    ax.legend(

        handles=[

            Patch(
                color="#93c5fd",
                label="Slope âm",
            ),

            Patch(
                color="#fdba74",
                label="Slope dương",
            ),

            Patch(
                color="#f8fafc",
                label="Slope bằng 0",
            ),

            Patch(
                color="#d1d5db",
                label="Không kiểm định",
            ),
        ],

        loc="upper center",

        bbox_to_anchor=(
            0.5,
            -0.1,
        ),

        ncol=4,
    )

    save_chart(
        fig,
        "monthly_trend_heatmap.png",
    )


def main():

    print("=" * 80)

    print("WEBGIS QUANG TRI")

    print("TREND CHARTS 2010-2025")

    monthly, annual, seasonal, results = (
        load_data()
    )

    count = 0

    for indicator, config in (
        INDICATORS.items()
    ):

        create_monthly_chart(
            monthly,
            indicator,
            config,
        )

        count += 1

        create_annual_chart(
            annual,
            results,
            indicator,
            config,
        )

        count += 1

        create_seasonal_chart(
            seasonal,
            indicator,
            config,
        )

        count += 1

    create_quality_heatmap(
        monthly
    )

    count += 1

    create_fdr_chart(
        results
    )

    count += 1

    create_monthly_trend_heatmap(
        results
    )

    count += 1

    print("=" * 80)

    print(
        "MONTHLY_RECORDS:",
        len(monthly),
    )

    print(
        "ANNUAL_RECORDS:",
        len(annual),
    )

    print(
        "SEASONAL_RECORDS:",
        len(seasonal),
    )

    print(
        "TREND_RECORDS:",
        len(results),
    )

    print(
        "TOTAL_CHARTS:",
        count,
    )

    print(
        "OUTPUT_DIRECTORY:",
        OUTPUT_DIR,
    )

    print(
        "ALL_TASKS: SUCCESS"
    )


if __name__ == "__main__":
    main()
