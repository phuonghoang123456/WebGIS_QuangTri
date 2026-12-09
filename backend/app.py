
import os

from werkzeug.middleware.proxy_fix import ProxyFix

from flask import (
    Flask,
    g,
    jsonify,
    request,
)

from flask_cors import CORS

from flask_jwt_extended import (
    get_jwt,
    get_jwt_identity,
    verify_jwt_in_request,
)

from backend.config import get_config

from backend.extensions import (
    db,
    jwt,
    limiter,
)

# ==========================================
# MODELS
# ==========================================

from backend.models import User, WebGISLayer

from backend.models.otp_verification import (
    OTPVerification,
)

from backend.models.comparison import (
    Comparison,
    UsageEvent,
)

# ==========================================
# ROUTES
# ==========================================

from backend.routes.auth_routes import auth_bp

from backend.routes.admin_routes import admin_bp
from backend.routes.sync_routes import sync_bp

from backend.routes.layer_routes import layer_bp

from backend.routes.gee_routes import gee_bp

from backend.routes.ndvi_routes import ndvi_bp

from backend.routes.lst_routes import lst_bp

from backend.routes.tvdi_routes import tvdi_bp

from backend.routes.climate_routes import climate_bp
from backend.routes.research_routes import research_bp
from backend.routes.research_quality_routes import research_quality_bp
from backend.routes.research_tvdi_routes import research_tvdi_bp
from backend.routes.research_trend_routes import research_trend_bp
from backend.routes.final_research_routes import bp as final_research_bp
from backend.routes.statistics_routes import (
    statistics_bp,
)

from backend.routes.usage_routes import usage_bp

from backend.routes.password_routes import (
    password_bp,
)

from backend.routes.comparison_routes import (
    comparison_bp,
)

# ==========================================
# CLI COMMANDS
# ==========================================

from backend.commands.admin_commands import (
    register_admin_commands,
)

from backend.commands.recovery_commands import (
    register_recovery_commands,
)

from backend.services.mail_service import (
    register_mail_commands,
)


# ==========================================
# PUBLIC API PATHS
# ==========================================

PUBLIC_API_PATHS = {

    "/api/health",

    # Authentication

    "/api/auth/login",

    "/api/auth/google",

    # Registration OTP

    "/api/auth/register",

    "/api/auth/register/request-otp",

    # Existing account email verification

    "/api/auth/verify-email",

    "/api/auth/verify-email/request-otp",

    # Password recovery OTP

    "/api/auth/forgot-password",

    "/api/auth/reset-password",

}


# ==========================================
# DEFAULT WEBGIS LAYERS
# ==========================================

def seed_layers():

    defaults = [

        (
            "ndvi",
            "Chỉ số thực vật NDVI",
            "Chỉ số thực vật từ Landsat.",
            1,
        ),

        (
            "lst",
            "Nhiệt độ bề mặt LST",
            "Nhiệt độ bề mặt từ Landsat.",
            2,
        ),

        (
            "tvdi",
            "Chỉ số khô hạn TVDI",
            "Chỉ số khô hạn thực nghiệm.",
            3,
        ),

    ]

    for code, name, description, order in defaults:

        existing = WebGISLayer.query.filter_by(
            code=code
        ).first()

        if existing is None:

            db.session.add(

                WebGISLayer(

                    code=code,

                    name=name,

                    description=description,

                    source="GEE",

                    is_enabled=True,

                    display_order=order,

                )

            )

    db.session.commit()


# ==========================================
# APPLICATION FACTORY
# ==========================================

def create_app(test_config=None):

    app = Flask(__name__)

    # ======================================
    # APPLICATION CONFIGURATION
    # ======================================

    if test_config is None:

        app.config.update(
            get_config()
        )

    else:

        app.config.update(
            test_config
        )

    # ======================================
    # TRUSTED PROXY CONFIGURATION
    # ======================================

    trusted_proxies = app.config.get(
        "TRUSTED_PROXY_COUNT",
        0,
    )

    if trusted_proxies:

        app.wsgi_app = ProxyFix(

            app.wsgi_app,

            x_for=trusted_proxies,

            x_proto=0,

            x_host=0,

            x_port=0,

            x_prefix=0,

        )

    # ======================================
    # JWT CONFIGURATION
    # ======================================

    app.config.setdefault(

        "JWT_TOKEN_LOCATION",

        ["headers"],

    )

    app.config.setdefault(

        "JWT_ERROR_MESSAGE_KEY",

        "message",

    )

    # ======================================
    # INITIALIZE EXTENSIONS
    # ======================================

    db.init_app(app)

    jwt.init_app(app)

    limiter.init_app(app)

    # ======================================
    # CORS CONFIGURATION
    # ======================================

    CORS(

        app,

        resources={

            r"/api/*": {

                "origins": app.config.get(

                    "CORS_ORIGINS",

                    [

                        "http://127.0.0.1:5173",

                        "http://localhost:5173",

                    ],

                ),

                "allow_headers": [

                    "Content-Type",

                    "Authorization",

                ],

                "methods": [

                    "GET",

                    "POST",

                    "PATCH",

                    "OPTIONS",

                ],

            }

        },

    )

    # ======================================
    # REGISTER BLUEPRINTS
    # ======================================

    # Authentication and account management

    app.register_blueprint(auth_bp)

    app.register_blueprint(admin_bp)
    app.register_blueprint(sync_bp)

    app.register_blueprint(password_bp)

    # WebGIS layers

    app.register_blueprint(layer_bp)

    app.register_blueprint(gee_bp)

    # Remote sensing indices

    app.register_blueprint(ndvi_bp)

    app.register_blueprint(lst_bp)

    app.register_blueprint(tvdi_bp)

    # Climate analysis

    app.register_blueprint(climate_bp)
    app.register_blueprint(research_bp)
    app.register_blueprint(research_quality_bp)
    app.register_blueprint(research_tvdi_bp)
    app.register_blueprint(research_trend_bp)
    app.register_blueprint(final_research_bp)

    # Statistics

    app.register_blueprint(statistics_bp)

    # Usage tracking

    app.register_blueprint(usage_bp)

    # Comparison analysis

    app.register_blueprint(comparison_bp)

    # ======================================
    # JWT TOKEN VALIDATION
    # ======================================

    @jwt.token_in_blocklist_loader

    def check_token_revoked(
        jwt_header,
        jwt_payload,
    ):

        identity = jwt_payload.get(
            "sub"
        )

        try:

            user_id = int(identity)

        except (TypeError, ValueError):

            return True

        user = db.session.get(

            User,

            user_id,

        )

        # Account does not exist or is disabled.

        if (
            user is None
            or not user.is_active
        ):

            return True

        # Check token version.
        # Old JWTs are revoked after logout
        # or password recovery.

        if (
            jwt_payload.get("token_version")
            != user.token_version
        ):

            return True

        # Normal users must verify Gmail.

        if (
            user.role == "USER"
            and not user.email_verified
        ):

            return True

        # Administrator accounts are exempt
        # from mandatory email verification.

        g.current_user = user

        return False

    # ======================================
    # JWT ERROR HANDLERS
    # ======================================

    @jwt.unauthorized_loader

    def missing_token(reason):

        return jsonify({

            "message": (
                "Vui lòng đăng nhập."
            ),

        }), 401

    @jwt.invalid_token_loader

    def invalid_token(reason):

        return jsonify({

            "message": (
                "Token không hợp lệ."
            ),

        }), 401

    @jwt.expired_token_loader

    def expired_token(header, payload):

        return jsonify({

            "message": (
                "Phiên đăng nhập đã hết hạn."
            ),

        }), 401

    @jwt.revoked_token_loader

    def revoked_token(header, payload):

        return jsonify({

            "message": (
                "Phiên đăng nhập không còn hợp lệ."
            ),

        }), 401

    # ======================================
    # PROTECT API ROUTES
    # ======================================

    @app.before_request

    def protect_api():

        # Allow CORS preflight requests.

        if request.method == "OPTIONS":

            return None

        path = request.path.rstrip("/")

        # Only protect API routes.

        if not path.startswith("/api/"):

            return None

        # Public authentication endpoints.

        if path in PUBLIC_API_PATHS:

            return None

        # Require valid JWT.

        verify_jwt_in_request()

        # ==================================
        # ADMIN AUTHORIZATION
        # ==================================

        if path.startswith("/api/admin/"):

            user = g.current_user

            if user.role != "ADMIN":

                return jsonify({

                    "message": (
                        "Bạn không có quyền Admin."
                    ),

                }), 403

        # ==================================
        # WEBGIS LAYER AUTHORIZATION
        # ==================================

        index = None

        for code in (
            "ndvi",
            "lst",
            "tvdi",
        ):

            if path.startswith(
                f"/api/{code}/"
            ):

                index = code

                break

        # Protect index statistics.

        if path in (

            "/api/statistics/index",

            "/api/statistics/monthly",

        ):

            index = request.args.get(

                "index",

                "",

            ).lower()

        # Check whether the requested
        # WebGIS layer is enabled.

        if index in (
            "ndvi",
            "lst",
            "tvdi",
        ):

            layer = WebGISLayer.query.filter_by(

                code=index

            ).first()

            if (
                layer is None
                or not layer.is_enabled
            ):

                return jsonify({

                    "message": (
                        "Lớp dữ liệu hiện đang bị tắt."
                    ),

                }), 403

        return None

    # ======================================
    # HEALTH CHECK
    # ======================================

    @app.get("/api/health")

    def health():

        return jsonify({

            "status": "ok",

            "service": "WebGIS Quang Tri",

        })

    # ======================================
    # API ROUTE LIST
    # ======================================

    @app.get("/api/routes")

    def routes():

        if g.current_user.role != "ADMIN":

            return jsonify({

                "message": (
                    "Không có quyền truy cập."
                ),

            }), 403

        paths = sorted({

            rule.rule

            for rule in app.url_map.iter_rules()

            if rule.rule.startswith("/api/")

        })

        return jsonify(paths)

    # ======================================
    # SECURITY HEADERS
    # ======================================

    @app.after_request

    def security_headers(response):

        response.headers[
            "X-Content-Type-Options"
        ] = "nosniff"

        response.headers[
            "X-Frame-Options"
        ] = "DENY"

        response.headers[
            "Referrer-Policy"
        ] = "no-referrer"

        response.headers[
            "Permissions-Policy"
        ] = (

            "camera=(), "

            "microphone=(), "

            "geolocation=()"

        )

        # Prevent caching of API responses.

        if request.path.startswith("/api/"):

            response.headers[
                "Cache-Control"
            ] = "no-store"

            response.headers[
                "Content-Security-Policy"
            ] = (

                "default-src 'none'; "

                "frame-ancestors 'none'; "

                "base-uri 'none'"

            )

        # Enable HSTS in production.

        if app.config.get("PRODUCTION"):

            response.headers[
                "Strict-Transport-Security"
            ] = "max-age=31536000"

        return response

    # ======================================
    # APPLICATION ERROR HANDLERS
    # ======================================

    @app.errorhandler(413)

    def too_large(error):

        return jsonify({

            "message": (
                "Yêu cầu hoặc tệp quá lớn."
            ),

        }), 413

    @app.errorhandler(429)

    def too_many_requests(error):

        return jsonify({

            "message": (
                "Quá nhiều yêu cầu. "
                "Vui lòng thử lại sau."
            ),

        }), 429

    @app.errorhandler(500)

    def internal_error(error):

        db.session.rollback()

        return jsonify({

            "message": (
                "Không thể hoàn tất yêu cầu. "
                "Vui lòng thử lại sau."
            ),

        }), 500

    # ======================================
    # REGISTER CLI COMMANDS
    # ======================================

    # Existing administrator commands.

    register_admin_commands(app)

    # Preserve legacy mail and cleanup commands.
    # Do not run the old mail worker for OTP.

    register_mail_commands(app)

    # Administrator password recovery command.
    # Added in Stage 5.

    register_recovery_commands(app)

    # ======================================
    # DATABASE INITIALIZATION
    # ======================================

    if app.config.get(

        "AUTO_CREATE_DB",

        not app.config.get(
            "PRODUCTION",
            False,
        ),

    ):

        with app.app_context():

            db.create_all()

            seed_layers()

    return app


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    application = create_app()

    application.run(

        host=os.getenv(

            "FLASK_HOST",

            "127.0.0.1",

        ),

        port=int(

            os.getenv(

                "FLASK_PORT",

                "5000",

            )

        ),

        debug=False,

    )
