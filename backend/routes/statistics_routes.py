
from flask import Blueprint, current_app, jsonify, request
from backend.routes.date_range import (
    parse_period,
    end_exclusive,
)
from backend.services.statistics_service import (
    get_dashboard_statistics,
    get_index_statistics,
)

statistics_bp = Blueprint("statistics", __name__)


@statistics_bp.get("/api/statistics/dashboard")
def dashboard_statistics():
    try:
        start, end = parse_period()

        result = get_dashboard_statistics(
            year=start.year,
            start_date=start.isoformat(),
            end_date=end_exclusive(end),
        )

        return jsonify(result), 200

    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    except Exception:
        current_app.logger.exception(
            "Dashboard analysis failed"
        )
        return jsonify(
            error=(
                "Không thể tính toán Dashboard. "
                "Kiểm tra log Backend để biết chi tiết."
            )
        ), 500


@statistics_bp.get("/api/statistics/index")
def index_statistics():
    try:
        start, end = parse_period()

        index = request.args.get(
            "index", "ndvi"
        ).strip().lower()

        result = get_index_statistics(
            index=index,
            year=start.year,
            start_date=start.isoformat(),
            end_date=end_exclusive(end),
        )

        return jsonify(result), 200

    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    except Exception:
        current_app.logger.exception(
            "Index statistics failed"
        )
        return jsonify(
            error=(
                "Không thể tính thống kê chỉ số. "
                "Kiểm tra log Backend."
            )
        ), 500
    
# ==========================================
# MONTHLY STATISTICS API
# ==========================================

from backend.services.monthly_statistics_service import (
    get_monthly_statistics,
)

from backend.security.permissions import login_required


@statistics_bp.get("/api/statistics/monthly")
@login_required
def monthly_statistics():
    try:
        start, end = parse_period()

        index = request.args.get(
            "index", "ndvi"
        ).strip().lower()

        result = get_monthly_statistics(
            index=index,
            start=start,
            end=end,
        )

        if result["summary"]["available_months"] == 0:
            return jsonify({
                "error": (
                    "Không có dữ liệu hợp lệ "
                    "trong khoảng thời gian đã chọn."
                ),
                "result": result,
            }), 503

        return jsonify(result), 200

    except ValueError as error:
        return jsonify({
            "error": str(error),
        }), 400

    except Exception:
        current_app.logger.exception(
            "Monthly statistics failed"
        )

        return jsonify({
            "error": (
                "Không thể tính thống kê theo tháng. "
                "Hãy kiểm tra Google Earth Engine."
            ),
        }), 503
