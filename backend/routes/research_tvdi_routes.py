
from functools import wraps

from flask import (
    Blueprint,
    jsonify,
    request,
    send_file,
    current_app,
)

from flask_jwt_extended import (
    jwt_required,
)

from backend.services.tvdi_config import (
    get_tvdi_config,
)

from backend.services.research_tvdi_service import (
    get_analysis,
    get_scatter_data,
    get_tvdi_tiles,
    read_experiment_data,
    get_evaluation_data,
    get_experiment_file,
    validate_period,
)


research_tvdi_bp = Blueprint(
    "research_tvdi",
    __name__,
    url_prefix="/api/research/tvdi",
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
                "status": "NOT_FOUND",

                "message": (
                    "Experiment data file not found"
                ),
            }), 404

        except Exception:

            current_app.logger.exception(
                "Research TVDI API error"
            )

            return jsonify({
                "status": "ERROR",

                "message": (
                    "Unable to process TVDI data"
                ),
            }), 503

    return wrapper


def parse_month():
    year = request.args.get("year")

    month = request.args.get("month")

    if year is None or month is None:
        raise ValueError(
            "Both year and month are required"
        )

    try:

        year = int(year)

        month = int(month)

    except ValueError:

        raise ValueError(
            "Year and month must be integers"
        )

    validate_period(
        year,
        month,
    )

    return year, month


@research_tvdi_bp.get("/config")
@jwt_required()
@handle_errors
def configuration():

    return jsonify({
        "status": "SUCCESS",

        "configuration": get_tvdi_config(),
    })


@research_tvdi_bp.get("/analysis")
@jwt_required()
@handle_errors
def analysis():

    year, month = parse_month()

    return jsonify(
        get_analysis(year, month)
    )


@research_tvdi_bp.get("/scatter")
@jwt_required()
@handle_errors
def scatter():

    year, month = parse_month()

    return jsonify(
        get_scatter_data(year, month)
    )


@research_tvdi_bp.get("/tiles")
@jwt_required()
@handle_errors
def tiles():

    year, month = parse_month()

    return jsonify(
        get_tvdi_tiles(year, month)
    )


@research_tvdi_bp.get("/sensitivity")
@jwt_required()
@handle_errors
def sensitivity():

    return jsonify(
        read_experiment_data(
            "sensitivity"
        )
    )


@research_tvdi_bp.get("/resolution")
@jwt_required()
@handle_errors
def resolution():

    return jsonify(
        read_experiment_data(
            "resolution"
        )
    )


@research_tvdi_bp.get("/evaluation")
@jwt_required()
@handle_errors
def evaluation():

    return jsonify(
        get_evaluation_data()
    )


@research_tvdi_bp.get("/download")
@jwt_required()
@handle_errors
def download():

    dataset = request.args.get(
        "dataset",
        "sensitivity",
    )

    path = get_experiment_file(
        dataset
    )

    return send_file(
        path,

        mimetype="text/csv",

        as_attachment=True,

        download_name=path.name,
    )
