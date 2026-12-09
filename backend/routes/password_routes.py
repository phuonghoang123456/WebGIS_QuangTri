
from flask import (
    Blueprint,
    jsonify,
    request,
    current_app,
)

from backend.extensions import (
    db,
    limiter,
)

from backend.services.otp_service import (
    OTPError,
)

from backend.services.password_otp_service import (
    PasswordRecoveryError,
    request_password_reset,
    reset_password_with_otp,
)


password_bp = Blueprint(
    "password_reset",
    __name__,
    url_prefix="/api/auth",
)


# ==========================================
# FORGOT PASSWORD - REQUEST OTP
# ==========================================

@password_bp.post("/forgot-password")
@limiter.limit("5 per hour")
def forgot_password():

    data = request.get_json(
        silent=True
    )

    try:

        result = request_password_reset(
            data
        )

        return jsonify(result), 200

    except (PasswordRecoveryError, OTPError) as error:

        db.session.rollback()

        return jsonify({

            "message": str(error),

        }), 400

    except Exception:

        db.session.rollback()

        current_app.logger.error(
            "Password OTP request failed."
        )

        return jsonify({

            "message": (
                "Không thể xử lý yêu cầu. "
                "Vui lòng thử lại sau."
            ),

        }), 503


# ==========================================
# RESET PASSWORD - VERIFY OTP
# ==========================================

@password_bp.post("/reset-password")
@limiter.limit("20 per hour")
@limiter.limit("5 per minute")
def reset_password():

    data = request.get_json(
        silent=True
    )

    try:

        result = reset_password_with_otp(
            data
        )

        return jsonify(result), 200

    except PasswordRecoveryError as error:

        db.session.rollback()

        return jsonify({

            "message": str(error),

        }), 400

    except OTPError:

        db.session.rollback()

        return jsonify({

            "message": (
                "Mã OTP không hợp lệ "
                "hoặc đã hết hạn."
            ),

        }), 400

    except Exception:

        db.session.rollback()

        current_app.logger.error(
            "Password OTP verification failed."
        )

        return jsonify({

            "message": (
                "Không thể đặt lại mật khẩu. "
                "Vui lòng thử lại sau."
            ),

        }), 503
