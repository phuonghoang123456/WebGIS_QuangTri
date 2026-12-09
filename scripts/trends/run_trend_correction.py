
from pathlib import Path

import pandas as pd

from backend.services.trend_correction_service import (
    analyze_corrected_results,
)


ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = (
    ROOT
    / "data"
    / "trends"
    / "results"
)

INPUT_FILE = (
    OUTPUT_DIR
    / "all_trends_2010_2025.json"
)


def main():

    if not INPUT_FILE.is_file():

        raise FileNotFoundError(
            INPUT_FILE
        )

    frame = pd.read_json(
        INPUT_FILE
    )

    if len(frame) != 96:

        raise ValueError(
            "Expected 96 trend records"
        )

    result = analyze_corrected_results(
        frame
    )

    csv_path = (
        OUTPUT_DIR
        / "corrected_trends_2010_2025.csv"
    )

    json_path = (
        OUTPUT_DIR
        / "corrected_trends_2010_2025.json"
    )

    result.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig",
    )

    result.to_json(
        json_path,
        orient="records",
        force_ascii=False,
        indent=4,
        double_precision=15,
    )

    evaluated = result[
        result["p_value_fdr"].notna()
    ]

    original_significant = evaluated[
        evaluated["p_value"].le(0.05)
    ]

    corrected_significant = evaluated[
        evaluated["significant_fdr"]
    ]

    autocorrelation = result[
        result["interpretation_status"].eq(
            "AUTOCORRELATION_WARNING"
        )
    ]

    unknown_autocorrelation = result[
        result["interpretation_status"].eq(
            "AUTOCORRELATION_UNKNOWN"
        )
    ]

    seasonal_warning = result[
        result["interpretation_status"].eq(
            "SEASONAL_DEPENDENCE_WARNING"
        )
    ]

    print("=" * 100)

    print("WEBGIS QUANG TRI")

    print("TREND STATISTICAL CORRECTION")

    print("METHOD: BENJAMINI-HOCHBERG FDR")

    print("ALPHA: 0.05")

    print("=" * 100)

    print("\nORIGINAL SIGNIFICANT TRENDS:")

    columns = [
        "indicator",
        "period_type",
        "period_name",
        "observation_count",
        "sen_slope",
        "p_value",
        "p_value_fdr",
        "trend_fdr",
        "interpretation_status",
    ]

    print(
        original_significant[
            columns
        ].to_string(index=False)
    )

    print("\nSIGNIFICANT AFTER FDR:")

    if corrected_significant.empty:

        print("NONE")

    else:

        print(
            corrected_significant[
                columns
            ].to_string(index=False)
        )

    print("\nINTERPRETATION STATUS:")

    print(
        result[
            "interpretation_status"
        ].value_counts().to_string()
    )

    print("\n" + "=" * 100)

    print(
        "TOTAL_TRENDS:",
        len(result),
    )

    print(
        "EVALUATED_TRENDS:",
        len(evaluated),
    )

    print(
        "ORIGINAL_SIGNIFICANT:",
        len(original_significant),
    )

    print(
        "FDR_SIGNIFICANT:",
        len(corrected_significant),
    )

    print(
        "REMOVED_AFTER_FDR:",
        len(original_significant)
        - len(corrected_significant),
    )

    print(
        "AUTOCORRELATION_WARNINGS:",
        len(autocorrelation),
    )

    print(
        "AUTOCORRELATION_UNKNOWN:",
        len(unknown_autocorrelation),
    )

    print(
        "SEASONAL_DEPENDENCE_WARNINGS:",
        len(seasonal_warning),
    )

    print(
        "REQUIRES_STATISTICAL_REVIEW:",
        int(
            result[
                "requires_statistical_review"
            ].sum()
        ),
    )

    print("CSV_FILE:", csv_path)

    print("JSON_FILE:", json_path)

    print("ALL_TASKS: SUCCESS")


if __name__ == "__main__":
    main()
