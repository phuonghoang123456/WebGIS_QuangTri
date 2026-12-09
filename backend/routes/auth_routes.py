
import os

from flask import Blueprint, jsonify, request

from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    jwt_required,
)

from google.auth.transport import (
    requests as google_requests,
)

from google.oauth2 import id_token

from google.auth.exceptions import (
    GoogleAuthError,
)

from sqlalchemy.exc import IntegrityError

from backend.extensions import db, limiter

from backend.models.user import User, utc_now

from backend.security.permissions import (
    current_user,
)

from backend.services.otp_service import (
    OTPError,
    normalize_gmail,
    lock_email,
)

from backend.services.registration_service import (
    RegistrationError,
    request_registration_otp,
    complete_registration,
    find_gmail_users,
    request_existing_user_otp,
    verify_existing_user,
)


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/api/auth",
)


# ==========================================
# COMMON FUNCTIONS
# ==========================================

def normalize_email(value):

    return str(
        value or ""
    ).strip().lower()


def create_login_response(user):

    if (
        user.role == "USER"
        and not user.email_verified
    ):

        return jsonify({
            "message": (
                "Vui lòng xác minh Gmail "
                "trước khi đăng nhập."
            ),
            "code": "EMAIL_NOT_VERIFIED",
        }), 403

    token = create_access_token(
        identity=str(user.id),
        additional_claims={
            "token_version": user.token_version,
        },
    )

    return jsonify({
        "message": "Đăng nhập thành công.",
        "access_token": token,
        "user": user.to_dict(),
    })


def generate_google_username(google_sub):

    base = "google_" + google_sub[-16:]

    candidate = base[:50]

    counter = 1

    while User.query.filter_by(
        username=candidate
    ).first():

        suffix = f"_{counter}"

        candidate = (
            base[:50 - len(suffix)]
            + suffix
        )

        counter += 1

    return candidate


def registration_error_response(error):

    db.session.rollback()

    if isinstance(error, RegistrationError):

        return jsonify({
            "message": str(error),
        }), error.status

    return jsonify({
        "message": str(error),
    }), 400


# ==========================================
# REQUEST REGISTER OTP
# ==========================================

@auth_bp.post("/register/request-otp")
@limiter.limit("5 per hour")
def register_request_otp():

    data = request.get_json(silent=True)

    try:

        result = request_registration_otp(data)

        return jsonify(result), 200

    except (RegistrationError, OTPError) as error:

        return registration_error_response(error)


# ==========================================
# REGISTER WITH OTP
# ==========================================

@auth_bp.post("/register")
@limiter.limit("20 per hour")
def register():

    data = request.get_json(silent=True)

    try:

        user = complete_registration(data)

        return jsonify({
            "message": (
                "Đăng ký và xác minh Gmail "
                "thành công."
            ),
            "user": user,
        }), 201

    except (RegistrationError, OTPError) as error:

        return registration_error_response(error)

    except IntegrityError:

        db.session.rollback()

        return jsonify({
            "message": (
                "Tên đăng nhập hoặc Gmail "
                "đã được sử dụng."
            ),
        }), 409


# ==========================================
# VERIFY EXISTING USER
# ==========================================

@auth_bp.post("/verify-email/request-otp")
@limiter.limit("5 per hour")
def existing_user_request_otp():

    data = request.get_json(silent=True)

    try:

        result = request_existing_user_otp(data)

        return jsonify(result), 200

    except (RegistrationError, OTPError) as error:

        return registration_error_response(error)


@auth_bp.post("/verify-email")
@limiter.limit("20 per hour")
def existing_user_verify_email():

    data = request.get_json(silent=True)

    try:

        user = verify_existing_user(data)

        return jsonify({
            "message": (
                "Xác minh Gmail thành công. "
                "Vui lòng đăng nhập lại."
            ),
            "user": user,
        }), 200

    except (RegistrationError, OTPError) as error:

        return registration_error_response(error)


# ==========================================
# LOGIN WITH PASSWORD
# ==========================================

@auth_bp.post("/login")
@limiter.limit("10 per minute")
def login():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "message": "Dữ liệu JSON không hợp lệ.",
        }), 400

    email = normalize_email(
        data.get("email")
    )

    password = data.get("password")

    if (
        not isinstance(password, str)
        or len(password) > 128
    ):

        return jsonify({
            "message": (
                "Email hoặc mật khẩu không đúng."
            ),
        }), 401

    # First preserve the original login method.

    user = User.query.filter_by(
        email=email
    ).first()

    # New Gmail accounts are stored
    # in canonical form.

    if user is None:

        try:

            matches = find_gmail_users(email)

            if len(matches) == 1:

                user = matches[0]

        except OTPError:

            pass

    if (
        user is None
        or not user.is_active
        or not user.check_password(password)
    ):

        return jsonify({
            "message": (
                "Email hoặc mật khẩu không đúng."
            ),
        }), 401

    return create_login_response(user)


# ==========================================
# GOOGLE LOGIN
# ==========================================

@auth_bp.post("/google")
@limiter.limit("10 per minute")
def google_login():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "message": "Dữ liệu JSON không hợp lệ.",
        }), 400

    credential = data.get("credential")

    if (
        not isinstance(credential, str)
        or not credential
        or len(credential) > 10000
    ):

        return jsonify({
            "message": "Google ID token không hợp lệ.",
        }), 400

    client_id = os.getenv(
        "GOOGLE_CLIENT_ID", ""
    ).strip()

    if not client_id:

        return jsonify({
            "message": (
                "Chưa cấu hình Google Client ID."
            ),
        }), 503

    try:

        payload = id_token.verify_oauth2_token(
            credential,
            google_requests.Request(),
            client_id,
        )

    except (ValueError, GoogleAuthError):

        return jsonify({
            "message": "Xác thực Google thất bại.",
        }), 401

    google_sub = str(
        payload.get("sub") or ""
    )

    if (
        not google_sub
        or payload.get("email_verified") is not True
    ):

        return jsonify({
            "message": (
                "Tài khoản Google chưa được xác minh."
            ),
        }), 401

    try:

        email = normalize_gmail(
            payload.get("email")
        )

    except OTPError:

        return jsonify({
            "message": (
                "Vui lòng sử dụng tài khoản Gmail."
            ),
        }), 400

    try:

        lock_email(email)

        user = User.query.filter_by(
            google_sub=google_sub
        ).first()

        matches = find_gmail_users(email)

        if user is not None:

            if (
                not user.is_active
                or user.role != "USER"
            ):

                db.session.rollback()

                return jsonify({
                    "message": (
                        "Tài khoản không được phép đăng nhập."
                    ),
                }), 403

            if (
                normalize_gmail(user.email) != email
                or len(matches) != 1
                or matches[0].id != user.id
            ):

                db.session.rollback()

                return jsonify({
                    "message": (
                        "Tài khoản cần được "
                        "quản trị viên hỗ trợ."
                    ),
                }), 409

            # Google has already authenticated
            # ownership of this Gmail address.

            if not user.email_verified:

                user.email_verified = True

                user.email_verified_at = utc_now()

            db.session.commit()

            return create_login_response(user)

        # Never automatically link a Google
        # identity to an existing local account.

        if matches:

            db.session.rollback()

            return jsonify({
                "message": (
                    "Gmail này đã có tài khoản WebGIS. "
                    "Vui lòng đăng nhập bằng "
                    "phương thức đã đăng ký."
                ),
            }), 409

        user = User(
            username=generate_google_username(
                google_sub
            ),
            email=email,
            google_sub=google_sub,
            password_hash=None,
            role="USER",
            is_active=True,
            email_verified=True,
            email_verified_at=utc_now(),
        )

        db.session.add(user)

        db.session.commit()

        return create_login_response(user)

    except OTPError as error:

        db.session.rollback()

        return jsonify({
            "message": str(error),
        }), 400

    except IntegrityError:

        db.session.rollback()

        return jsonify({
            "message": (
                "Không thể tạo tài khoản Google. "
                "Vui lòng thử lại."
            ),
        }), 409


# ==========================================
# CURRENT USER
# ==========================================

@auth_bp.get("/me")
@jwt_required()
def me():

    user = current_user()

    return jsonify({
        "user": user.to_dict(),
    })


# ==========================================
# LOGOUT
# ==========================================

@auth_bp.post("/logout")
@jwt_required()
def logout():

    user = current_user()

    claims = get_jwt()

    if (
        claims.get("token_version")
        != user.token_version
    ):

        return jsonify({
            "message": (
                "Phiên đăng nhập không hợp lệ."
            ),
        }), 401

    user.revoke_sessions()

    db.session.commit()

    return jsonify({
        "message": "Đăng xuất thành công.",
    })
