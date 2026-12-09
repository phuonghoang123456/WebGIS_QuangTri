from flask import Blueprint, jsonify, request
from sqlalchemy import func, select

from backend.extensions import db, limiter
from backend.models.comparison import UsageEvent
from backend.models.user import User
from backend.security.permissions import current_user, login_required, role_required

usage_bp = Blueprint('usage_tracking', __name__)
VALID_TYPES = ('ndvi', 'lst', 'tvdi', 'climate', 'comparison')
VALID_KINDS = ('analysis', 'csv_export')


@usage_bp.post('/api/usage/events')
@login_required
@limiter.limit('60 per minute')
def create_usage_event():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(message='Dữ liệu JSON không hợp lệ.'), 400
    kind, analysis_type = payload.get('kind'), payload.get('analysis_type')
    details = payload.get('details', '')
    if kind not in VALID_KINDS or analysis_type not in VALID_TYPES or not isinstance(details, str):
        return jsonify(message='Loại hoạt động hoặc chi tiết không hợp lệ.'), 400
    if kind == 'analysis' and analysis_type == 'comparison':
        return jsonify(message='Lượt so sánh được ghi nhận tự động ở máy chủ.'), 400
    db.session.add(UsageEvent(user_id=current_user().id, kind=kind, analysis_type=analysis_type,
                             details=details[:500]))
    db.session.commit()
    return jsonify(message='Đã ghi nhận hoạt động.'), 201


@usage_bp.get('/api/admin/usage/summary')
@role_required('ADMIN')
def usage_summary():
    rows = db.session.execute(select(UsageEvent.kind, UsageEvent.analysis_type, func.count())
                              .group_by(UsageEvent.kind, UsageEvent.analysis_type)).all()
    by_type = dict.fromkeys(VALID_TYPES, 0)
    analyses_total = exports_total = 0
    for kind, analysis_type, count in rows:
        if kind == 'analysis':
            analyses_total += count
            by_type[analysis_type] = count
        elif kind == 'csv_export':
            exports_total += count
    return jsonify(analyses_total=analyses_total, exports_total=exports_total, by_type=by_type,
                   users_total=User.query.count(), users_active=User.query.filter_by(is_active=True).count())


@usage_bp.get('/api/admin/usage/events')
@role_required('ADMIN')
def usage_events():
    kind = request.args.get('kind', 'analysis')
    if kind not in VALID_KINDS:
        return jsonify(message='Loại sự kiện không hợp lệ.'), 400
    try:
        limit = min(200, max(1, int(request.args.get('limit', 100))))
    except ValueError:
        return jsonify(message='Giới hạn không hợp lệ.'), 400
    rows = db.session.execute(select(UsageEvent, User.username)
                              .outerjoin(User, User.id == UsageEvent.user_id)
                              .where(UsageEvent.kind == kind)
                              .order_by(UsageEvent.created_at.desc(), UsageEvent.id.desc())
                              .limit(limit)).all()
    return jsonify(
        total=UsageEvent.query.filter_by(kind=kind).count(),
        events=[{'id': row.id, 'created_at': row.created_at.isoformat(), 'kind': row.kind,
                 'analysis_type': row.analysis_type, 'details': row.details, 'username': username}
                for row, username in rows],
    )