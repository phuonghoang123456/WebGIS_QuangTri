from flask import Blueprint,jsonify,request
from flask_jwt_extended import jwt_required
from backend.services import final_research_service as service
bp=Blueprint('final_research',__name__,url_prefix='/api/research/final')
@bp.get('/<kind>')
@jwt_required()
def get(kind):
    funcs={'correlations':service.correlations,'areas':service.areas,'events':service.events,'validation':service.validation}
    try:
        if kind in ("lagged", "sensitivity", "yearly_quality"):
            from backend.services.research_completion_service import results
            return jsonify(records=results(kind))
        if kind=='spatial': return jsonify(service.spatial_change(request.args.get('a',''),request.args.get('b','')))
        if kind not in funcs: return jsonify(message='Unknown dataset'),404
        return jsonify(records=funcs[kind]())
    except ValueError as e: return jsonify(message=str(e)),400
    except Exception: return jsonify(message='Research data unavailable'),503
