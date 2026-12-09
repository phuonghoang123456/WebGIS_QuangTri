
from functools import wraps

from flask import (
    Blueprint,
    jsonify,
    request,
    send_file,
    current_app,
)

from flask_jwt_extended import jwt_required

from backend.services.research_trend_service import (
    TrendDataError,
    get_summary,
    get_monthly_data,
    get_annual_data,
    get_seasonal_data,
    get_calendar_month_data,
    get_trend_analysis,
    get_quality_data,
    get_charts,
    get_chart_file,
    get_data_file,
    get_methodology,
)


research_trend_bp = Blueprint(

    "research_trend",

    __name__,

    url_prefix="/api/research/trends",
)


def handle_errors(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        try:

            return function(
                *args,
                **kwargs,
            )

        except ValueError as error:

            return jsonify({

                "status": "ERROR",

                "message": str(error),

            }), 400

        except FileNotFoundError:

            return jsonify({

                "status": "ERROR",

                "message": "Không tìm thấy tệp.",

            }), 404

        except TrendDataError as error:

            return jsonify({

                "status": "DATA_UNAVAILABLE",

                "message": str(error),

            }), 503

        except Exception:

            current_app.logger.exception(
                "Research trend API error"
            )

            return jsonify({

                "status": "ERROR",

                "message": (
                    "Không thể xử lý dữ liệu "
                    "phân tích xu hướng."
                ),

            }), 500

    return wrapper


def get_integer_argument(
    name,
    default=None,
):

    value = request.args.get(name)

    if value is None:

        return default

    try:

        return int(value)

    except ValueError:

        raise ValueError(
            f"Invalid integer: {name}"
        )


def get_year_arguments():

    return (

        get_integer_argument(
            "start_year",
            2010,
        ),

        get_integer_argument(
            "end_year",
            2025,
        ),
    )


@research_trend_bp.get("/summary")
@jwt_required()
@handle_errors
def summary():

    return jsonify(
        get_summary()
    )


@research_trend_bp.get("/monthly")
@jwt_required()
@handle_errors
def monthly():

    indicator = request.args.get(
        "indicator",
        "temperature",
    )

    start_year, end_year = (
        get_year_arguments()
    )

    return jsonify(
        get_monthly_data(
            indicator,
            start_year,
            end_year,
        )
    )


@research_trend_bp.get("/annual")
@jwt_required()
@handle_errors
def annual():

    indicator = request.args.get(
        "indicator"
    )

    start_year, end_year = (
        get_year_arguments()
    )

    return jsonify(
        get_annual_data(
            indicator,
            start_year,
            end_year,
        )
    )


@research_trend_bp.get("/seasonal")
@jwt_required()
@handle_errors
def seasonal():

    indicator = request.args.get(
        "indicator"
    )

    season = request.args.get(
        "season"
    )

    start_year, end_year = (
        get_year_arguments()
    )

    return jsonify(
        get_seasonal_data(
            indicator,
            season,
            start_year,
            end_year,
        )
    )


@research_trend_bp.get("/calendar-month")
@jwt_required()
@handle_errors
def calendar_month():

    indicator = request.args.get(
        "indicator"
    )

    month = get_integer_argument(
        "month"
    )

    return jsonify(
        get_calendar_month_data(
            indicator,
            month,
        )
    )


@research_trend_bp.get("/analysis")
@jwt_required()
@handle_errors
def analysis():

    indicator = request.args.get(
        "indicator"
    )

    period_type = request.args.get(
        "period_type"
    )

    significant_value = (
        request.args.get(
            "significant_only",
            "false",
        ).lower()
    )

    if significant_value not in (
        "true",
        "false",
        "1",
        "0",
    ):

        raise ValueError(
            "Invalid significant_only value"
        )

    significant_only = (
        significant_value in (
            "true",
            "1",
        )
    )

    return jsonify(
        get_trend_analysis(
            indicator,
            period_type,
            significant_only,
        )
    )


@research_trend_bp.get("/quality")
@jwt_required()
@handle_errors
def quality():

    start_year, end_year = (
        get_year_arguments()
    )

    return jsonify(
        get_quality_data(
            start_year,
            end_year,
        )
    )


@research_trend_bp.get("/charts")
@jwt_required()
@handle_errors
def charts():

    records = get_charts()

    return jsonify({

        "total_charts": len(records),

        "records": records,
    })


@research_trend_bp.get("/charts/<filename>")
@jwt_required()
@handle_errors
def chart_image(filename):

    path = get_chart_file(
        filename
    )

    return send_file(

        path,

        mimetype="image/png",

        as_attachment=False,

        download_name=path.name,
    )


@research_trend_bp.get("/download")
@jwt_required()
@handle_errors
def download():

    dataset = request.args.get(
        "dataset",
        "analysis",
    )

    path = get_data_file(
        dataset
    )

    return send_file(

        path,

        mimetype="text/csv",

        as_attachment=True,

        download_name=path.name,
    )


@research_trend_bp.get("/methodology")
@jwt_required()
@handle_errors
def methodology():

    return jsonify(
        get_methodology()
    )
