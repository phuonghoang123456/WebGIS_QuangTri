"""Authenticated comparison snapshots, evidence-bound AI and station validation."""
import uuid
from datetime import timedelta, timezone

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from backend.extensions import db, limiter
from backend.models.comparison import Comparison, UsageEvent
from backend.models.user import utc_now
from backend.models.webgis_layer import WebGISLayer
from backend.security.permissions import login_required
from backend.services.comparison_service import compare_periods
from backend.services.gemini_service import AssessmentUnavailable, generate_assessment
from backend.services.reference_service import MAX_CSV_BYTES, validate_reference
from backend.services.forecast_review import fingerprint, narrative
from backend.services.forecast_service import (
    ForecastDataError, HORIZONS, INDICATORS, forecast,
)

comparison_bp = Blueprint("comparison", __name__, url_prefix="/api/comparison")


def user_bucket():
    return f"user:{get_jwt_identity()}"


def _owned(comparison_id, lock=False):
    query = select(Comparison).where(
        Comparison.id == comparison_id, Comparison.user_id == int(get_jwt_identity())
    ).execution_options(populate_existing=True)
    if lock:
        query = query.with_for_update()
    return db.session.execute(query).scalar_one_or_none()


def _public(record):
    return {**record.result, "comparison_id": record.id,
            "reference": record.reference_result, "assessment_result": record.assessment}


def _layers_enabled():
    """Comparison must not bypass the administrator's disabled-layer policy."""
    enabled = {row.code for row in WebGISLayer.query.filter_by(is_enabled=True).all()}
    return all(code in enabled for code in ("ndvi", "lst", "tvdi"))


@comparison_bp.post("")
@login_required
@limiter.limit("6 per hour", key_func=user_bucket)
@limiter.limit("30 per hour")
def create_comparison():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or set(payload) != {"period_a", "period_b"}:
        return jsonify(message="Chỉ gửi period_a và period_b với ngày bắt đầu/kết thúc."), 400
    if not _layers_enabled():
        return jsonify(message="Một lớp NDVI/LST/TVDI đang bị quản trị viên tắt; chưa thể so sánh tổng hợp."), 403
    try:
        result = compare_periods(payload["period_a"], payload["period_b"])
    except ValueError as error:
        return jsonify(message=str(error)), 400
    except Exception as error:
        current_app.logger.warning("Comparison computation failed (%s)", type(error).__name__)
        return jsonify(message="Không thể tính dữ liệu GEE. Kiểm tra quyền truy cập, hạn mức và khoảng ngày; dữ liệu không được thay bằng số mẫu."), 503
    record = Comparison(user_id=int(get_jwt_identity()), result=result)
    db.session.add(record)
    a, b = result["periods"]["a"], result["periods"]["b"]
    db.session.add(UsageEvent(user_id=int(get_jwt_identity()), kind="analysis", analysis_type="comparison",
                             details=f"A: {a['start_date']}–{a['end_date']}; B: {b['start_date']}–{b['end_date']}"))
    db.session.commit()
    return jsonify(_public(record)), 201


@comparison_bp.get("/<uuid:comparison_id>")
@login_required
def get_comparison(comparison_id):
    record = _owned(str(comparison_id))
    if record is None:
        return jsonify(message="Không tìm thấy kết quả so sánh."), 404
    return jsonify(_public(record))


@comparison_bp.post("/<uuid:comparison_id>/assessment")
@login_required
@limiter.limit("6 per hour", key_func=user_bucket)
@limiter.limit("30 per hour")
@limiter.shared_limit("100 per day", scope="gemini-project", key_func=lambda: "all-users")
def assess_comparison(comparison_id):
    # A browser may send {}, but cannot inject statistics/prompts into the evidence.
    if request.data and request.get_json(silent=True) != {}:
        return jsonify(message="Nhận xét chỉ sử dụng kết quả đã lưu trên máy chủ."), 400
    record = _owned(str(comparison_id), lock=True)
    if record is None:
        return jsonify(message="Không tìm thấy kết quả so sánh."), 404
    if record.assessment:
        return jsonify(record.assessment)
    now = utc_now()
    started = record.ai_started_at
    if started is not None and started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    if started and started > now - timedelta(minutes=3):
        return jsonify(message="Gemini đang xử lý kết quả này; vui lòng đợi."), 409
    if not current_app.config.get("GEMINI_API_KEY"):
        return jsonify(message="Chưa cấu hình GEMINI_API_KEY trên máy chủ. Bạn vẫn xem được bảng, biểu đồ và nhận xét từ số liệu."), 503
    claim, version = str(uuid.uuid4()), record.evidence_version
    evidence, reference = record.result, record.reference_result
    record.ai_started_at, record.ai_request_id = now, claim
    db.session.commit()
    try:
        result = generate_assessment(evidence, reference)
    except AssessmentUnavailable as error:
        record = _owned(str(comparison_id), lock=True)
        if record and record.ai_request_id == claim:
            record.ai_started_at, record.ai_request_id = None, None
            db.session.commit()
        return jsonify(message=str(error)), 503
    except Exception as error:
        current_app.logger.warning("Assessment failed (%s)", type(error).__name__)
        record = _owned(str(comparison_id), lock=True)
        if record and record.ai_request_id == claim:
            record.ai_started_at, record.ai_request_id = None, None
            db.session.commit()
        return jsonify(message="Chưa thể tạo nhận xét AI. Bảng số liệu vẫn giữ nguyên."), 503
    record = _owned(str(comparison_id), lock=True)
    if not record or record.evidence_version != version or record.ai_request_id != claim:
        return jsonify(message="Dữ liệu đối chiếu vừa thay đổi. Hãy tạo lại nhận xét trên dữ liệu mới."), 409
    record.assessment = result
    record.ai_started_at, record.ai_request_id = None, None
    db.session.commit()
    return jsonify(result)


@comparison_bp.post("/<uuid:comparison_id>/reference")
@login_required
@limiter.limit("6 per hour", key_func=user_bucket)
@limiter.limit("30 per hour")
def compare_reference(comparison_id):
    record = _owned(str(comparison_id))
    if record is None:
        return jsonify(message="Không tìm thấy kết quả so sánh."), 404
    file = request.files.get("file")
    if not file or not (file.filename or "").lower().endswith(".csv"):
        return jsonify(message="Hãy chọn tệp CSV UTF-8."), 400
    if len(request.files) != 1:
        return jsonify(message="Chỉ gửi một tệp CSV."), 400
    try:
        result = validate_reference(record.result, file.stream.read(MAX_CSV_BYTES + 1), request.form)
    except ValueError as error:
        return jsonify(message=str(error)), 400
    except Exception as error:
        current_app.logger.warning("Reference calculation failed (%s)", type(error).__name__)
        return jsonify(message="Chưa thể lấy ERA5 tại trạm. Hãy kiểm tra GEE và thử lại."), 503
    record = _owned(str(comparison_id), lock=True)
    record.reference_result = result
    record.assessment = None
    record.evidence_version += 1
    record.ai_started_at, record.ai_request_id = None, None
    db.session.commit()
    return jsonify(result)

@comparison_bp.get("/forecast")
@login_required
@limiter.limit("30 per hour", key_func=user_bucket)
@limiter.limit("120 per hour")
def forecast_comparison():
    return _forecast_response(False)


@comparison_bp.post("/forecast/assessment")
@login_required
@limiter.limit("6 per hour", key_func=user_bucket)
@limiter.shared_limit("100 per day", scope="gemini-project", key_func=lambda: "all-users")
def forecast_assessment():
    return _forecast_response(True)


def _forecast_response(ai):
    # Only accept whitelisted indicators and horizons. No client supplied evidence.
    indicator = request.args.get("indicator", "temperature")
    months = request.args.get("months", "6")
    start = request.args.get("start", "now")
    if indicator not in INDICATORS or months not in {str(h) for h in HORIZONS} or start not in ("now", "origin"):
        return jsonify(message="Chọn chỉ số hợp lệ và khoảng 1, 3, 6, 12, 24, 36, 48 hoặc 60 tháng."), 400
    if indicator in ("ndvi", "lst", "tvdi"):
        layer = WebGISLayer.query.filter_by(code=indicator).first()
        if layer is None or not layer.is_enabled:
            return jsonify(message="Lớp dữ liệu đã bị quản trị viên tắt."), 403

    rows = []
    sync_warning = None
    try:
        # A missing sync table or query failure must not invalidate the historical CSV.
        # A savepoint preserves the surrounding authenticated request transaction.
        with db.session.begin_nested():
            if db.session.execute(text("SELECT to_regclass('research_sync_months')")).scalar():
                rows = db.session.execute(text(
                    "SELECT period, payload FROM research_sync_months "
                    "WHERE period >= '2026-01' ORDER BY period"
                )).mappings().all()
            else:
                sync_warning = "Chưa khởi tạo bảng đồng bộ; chỉ sử dụng chuỗi lịch sử 2010–2025."
    except SQLAlchemyError as error:
        current_app.logger.warning("Forecast sync lookup failed (%s)", type(error).__name__)
        sync_warning = "Chưa đọc được dữ liệu đồng bộ; chỉ sử dụng chuỗi lịch sử 2010–2025."
    try:
        result = forecast(indicator, int(months), sync_rows=rows, sync_warning=sync_warning, start=start)
        version = fingerprint(result)
        if not ai:
            return jsonify(**result, version=version)
        body = request.get_json(silent=True)
        if not isinstance(body,dict) or set(body) not in ({"version"},{"version","site","weather_version"}) or body.get("version") != version:
            return jsonify(message="Dữ liệu đã thay đổi. Vui lòng tính lại dự báo."), 409
        if result["status"] != "SUCCESS":
            return jsonify(message="Chưa đủ dữ liệu để nhận xét."), 422
        db.session.rollback()
        try:
            if "site" in body:
                from backend.services.weather_outlook import SITES,outlook
                if not isinstance(body["site"],str) or body["site"] not in SITES:
                    return jsonify(message="Điểm dự báo không hợp lệ."),400
                weather=outlook(body["site"])
                if fingerprint(weather["days"]) != body["weather_version"]:
                    return jsonify(message="Dự báo thời tiết vừa thay đổi. Hãy cập nhật bảng 7 ngày rồi thử lại."),409
                result["weather"]=weather
            return jsonify(narrative(result, current_app.config))
        except ValueError as exc:
            return jsonify(message=str(exc)), 503
    except ForecastDataError as error:
        return jsonify(message=str(error)), 503


@comparison_bp.get("/forecast/weather")
@login_required
@limiter.limit("60 per hour", key_func=user_bucket)
def forecast_weather():
    from backend.services.weather_outlook import SITES, outlook
    site=request.args.get("site", "dongha")
    if site not in SITES:
        return jsonify(message="Điểm dự báo không hợp lệ."),400
    try:
        data=outlook(site)
        return jsonify(**data,version=fingerprint(data["days"]))
    except ValueError as exc:
        return jsonify(message=str(exc)),503
