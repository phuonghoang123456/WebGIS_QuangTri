
from flask import Blueprint, jsonify, g, request
from flask_jwt_extended import verify_jwt_in_request

from backend.services.sync_service import (
    snapshot,
    enqueue,
)


sync_bp = Blueprint(
    "research_sync",
    __name__,
    url_prefix="/api/admin/sync",
)


# ==========================================
# KIỂM TRA QUYỀN QUẢN TRỊ
# ==========================================

@sync_bp.before_request
def admin_only():

    # Cho phép yêu cầu CORS Preflight.
    # Không thực hiện truy vấn hoặc đồng bộ dữ liệu.
    if request.method == "OPTIONS":
        return None

    # Xác thực JWT cho các yêu cầu chính thức.
    verify_jwt_in_request()

    current_user = getattr(g, "current_user", None)

    if current_user is None:
        return jsonify({
            "message": "Vui lòng đăng nhập."
        }), 401

    role = getattr(current_user, "role", None)

    if role != "ADMIN":
        return jsonify({
            "message": "Không có quyền quản trị."
        }), 403

    return None


# ==========================================
# LẤY TRẠNG THÁI ĐỒNG BỘ
# ==========================================

@sync_bp.get("")
def status():

    return jsonify(snapshot())


# ==========================================
# YÊU CẦU ĐỒNG BỘ DỮ LIỆU
# ==========================================

@sync_bp.post("")
def request_sync():

    job_id = enqueue()

    return jsonify({
        "id": job_id,
        "message": "Đã đưa yêu cầu vào hàng đợi."
    }), 202
