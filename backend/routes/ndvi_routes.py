
from backend.routes.date_range import parse_period, end_exclusive
from flask import Blueprint, current_app, jsonify, request

from backend.services.ndvi_service import (
    get_ndvi_tile,
    get_ndvi_statistics,
)

ndvi_bp = Blueprint("ndvi", __name__)


def parse_year():
    raw = request.args.get("year", "2020")

    try:
        year = int(raw)
    except (TypeError, ValueError):
        raise ValueError("Nam phai la so nguyen")

    if not 2013 <= year <= 2025:
        raise ValueError(
            "NDVI Landsat 8/9 ho tro nam 2013-2025"
        )

    return year


@ndvi_bp.get("/api/ndvi/tiles")
def ndvi_tiles():
    try:
        start, end = parse_period()
        return jsonify(get_ndvi_tile(start.year, start.isoformat(), end_exclusive(end)))

    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    except Exception as exc:
        return jsonify(error="Không thể lấy dữ liệu từ dịch vụ. Hãy kiểm tra cấu hình GEE và thử lại."), 503


@ndvi_bp.get("/api/ndvi/statistics")
def ndvi_statistics():
    try:
        start, end = parse_period()
        return jsonify(get_ndvi_statistics(start.year, start.isoformat(), end_exclusive(end)))

    except ValueError as exc:
        return jsonify(error=str(exc)), 400

    except Exception as exc:
        return jsonify(error="Không thể lấy dữ liệu từ dịch vụ. Hãy kiểm tra cấu hình GEE và thử lại."), 503