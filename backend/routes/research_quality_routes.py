
import json

from pathlib import Path

from flask import (
    Blueprint,
    jsonify,
    request,
    send_file,
    current_app,
)

from backend.routes.date_range import (
    parse_period,
    end_exclusive,
)

from backend.services.data_quality_service import (
    get_ndvi_quality,
    get_lst_quality,
)

from backend.services.data_harmonization_service import (
    get_harmonization_statistics,
)

from backend.services.data_completeness_service import (
    summarize_results,
)


research_quality_bp = Blueprint(
    "research_quality",
    __name__,
    url_prefix="/api/research/quality",
)


ROOT = Path(__file__).resolve().parents[2]

QUALITY_DIR = ROOT / "data" / "quality"

JSON_FILE = (
    QUALITY_DIR
    / "data_completeness_2010_2025.json"
)

CSV_FILE = (
    QUALITY_DIR
    / "data_completeness_2010_2025.csv"
)


def error_response(message, status_code):
    return jsonify({
        "status": "ERROR",
        "message": message,
    }), status_code


def handle_live_statistics(function):
    try:
        start, end = parse_period(
            min_year=2010,
            max_year=2025,
        )

        result = function(
            start.isoformat(),
            end_exclusive(end),
        )

        return jsonify(result), 200

    except ValueError as error:
        return error_response(
            str(error),
            400,
        )

    except Exception:
        current_app.logger.exception(
            "Research quality query failed"
        )

        return error_response(
            "Không thể truy vấn dữ liệu GEE.",
            503,
        )


def get_year_range():
    start_year = int(
        request.args.get("start_year", 2010)
    )

    end_year = int(
        request.args.get("end_year", 2025)
    )

    if not (
        2010 <= start_year
        <= end_year <= 2025
    ):
        raise ValueError(
            "Khoảng năm phải nằm trong "
            "giai đoạn 2010-2025."
        )

    return start_year, end_year


def load_records():
    if not JSON_FILE.is_file():
        raise FileNotFoundError(
            "Chưa có kết quả đánh giá "
            "chất lượng dữ liệu."
        )

    with JSON_FILE.open(
        "r",
        encoding="utf-8",
    ) as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError(
            "Invalid completeness data"
        )

    return records


def filter_records(
    records,
    start_year,
    end_year,
):
    return sorted(
        [
            row for row in records
            if start_year
            <= row["year"]
            <= end_year
        ],
        key=lambda row: row["period"],
    )


def handle_saved_error(error):
    if isinstance(error, FileNotFoundError):
        return error_response(
            str(error),
            404,
        )

    if isinstance(error, json.JSONDecodeError):
        current_app.logger.exception(
            "Invalid quality JSON file"
        )

        return error_response(
            "Tệp thống kê không hợp lệ.",
            500,
        )

    if isinstance(error, ValueError):
        return error_response(
            str(error),
            400,
        )

    current_app.logger.exception(
        "Saved quality query failed"
    )

    return error_response(
        "Không thể đọc kết quả thống kê.",
        500,
    )


@research_quality_bp.get("/ndvi")
def ndvi_quality():
    return handle_live_statistics(
        get_ndvi_quality
    )


@research_quality_bp.get("/lst")
def lst_quality():
    return handle_live_statistics(
        get_lst_quality
    )


@research_quality_bp.get("/harmonization")
def harmonization_quality():
    return handle_live_statistics(
        get_harmonization_statistics
    )


@research_quality_bp.get("/completeness")
def completeness():
    try:
        start_year, end_year = (
            get_year_range()
        )

        records = filter_records(
            load_records(),
            start_year,
            end_year,
        )

        expected_months = (
            end_year - start_year + 1
        ) * 12

        summary = summarize_results(
            records,
            expected_months,
        )

        status = (
            "SUCCESS"
            if summary["evaluated_months"]
            == expected_months
            else "INCOMPLETE"
        )

        return jsonify({
            "status": status,
            "start_year": start_year,
            "end_year": end_year,
            "count": len(records),
            "expected_months": expected_months,
            "data": records,
        }), 200

    except Exception as error:
        return handle_saved_error(error)


@research_quality_bp.get("/summary")
def quality_summary():
    try:
        start_year, end_year = (
            get_year_range()
        )

        records = filter_records(
            load_records(),
            start_year,
            end_year,
        )

        expected_months = (
            end_year - start_year + 1
        ) * 12

        summary = summarize_results(
            records,
            expected_months,
        )

        yearly_statistics = []

        for year in range(
            start_year,
            end_year + 1,
        ):
            year_records = [
                row for row in records
                if row["year"] == year
            ]

            year_summary = summarize_results(
                year_records,
                12,
            )

            yearly_statistics.append({
                "year": year,
                **year_summary,
            })

        status = (
            "SUCCESS"
            if summary["evaluated_months"]
            == expected_months
            else "INCOMPLETE"
        )

        return jsonify({
            "status": status,
            "start_year": start_year,
            "end_year": end_year,
            "summary": summary,
            "yearly_statistics": (
                yearly_statistics
            ),
        }), 200

    except Exception as error:
        return handle_saved_error(error)


@research_quality_bp.get("/download")
def download_quality():
    if not CSV_FILE.is_file():
        return error_response(
            "Không tìm thấy tệp CSV.",
            404,
        )

    return send_file(
        CSV_FILE,
        mimetype="text/csv",
        as_attachment=True,
        download_name=(
            "WebGIS_QuangTri_"
            "Data_Quality_2010_2025.csv"
        ),
    )
