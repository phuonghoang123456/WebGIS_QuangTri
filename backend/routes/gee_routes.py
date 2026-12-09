
from flask import Blueprint, current_app, jsonify

from backend.services.gee_service import (
    get_boundary_geojson,
    get_boundary_area,
)

gee_bp = Blueprint(
    "gee",
    __name__,
)


@gee_bp.get("/api/boundary")
def boundary():
    try:
        return jsonify(
            get_boundary_geojson()
        )
    except Exception:
        return jsonify(error="Không thể lấy dữ liệu GEE. Hãy kiểm tra cấu hình và thử lại."), 503


@gee_bp.get(
    "/api/boundary/statistics"
)
def boundary_statistics():
    try:
        return jsonify(
            area_km2=get_boundary_area(),
            name="Quang Tri",
            version="pre-2025",
        )
    except Exception:
        return jsonify(error="Không thể lấy dữ liệu GEE. Hãy kiểm tra cấu hình và thử lại."), 503