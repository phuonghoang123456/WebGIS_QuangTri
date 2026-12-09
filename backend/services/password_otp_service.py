
import uuid

from datetime import timedelta

from sqlalchemy import select, update

from backend.extensions import db

from backend.models.user import User, utc_now

from backend.models.otp_verification import (
    OTPVerification,
)

from backend.services.otp_config import (
    get_otp_config,
)

from backend.services.otp_service import (
    OTPError,
    normalize_gmail,
    request_otp,
    verify_otp,
    PURPOSE_PASSWORD_RESET,
)

from backend.services.registration_service import (
    find_gmail_users,
)


GENERIC_MESSAGE = (
    "Nếu tài khoản đủ điều kiện khôi phục, "
    "mã OTP sẽ được gửi đến Gmail của bạn."
)


class PasswordRecoveryError(RuntimeError):
    pass


# ==========================================
# VALIDATE NEW PASSWORD
# ==========================================

def validate_new_password(password):

    if (
        not isinstance(password, str)
        or not 12 <= len(password) <= 128
    ):

        raise PasswordRecoveryError(
            "Mật khẩu mới phải có 12-128 ký tự."
        )

    return password


# ==========================================
# FIND ELIGIBLE ACCOUNT
# ==========================================

def find_recovery_user(email):

    matches = find_gmail_users(email)

    if len(matches) != 1:

        return None

    user = matches[0]

    if (
        not user.is_active
        or not user.email_verified
        or not user.password_hash
    ):

        return None

    return user


# ==========================================
# GENERIC RESPONSE
# ==========================================

def generic_response(result=None):

    config = get_otp_config()

    if result is None:

        expires_at = (
            utc_now()
            + timedelta(
                minutes=config.ttl_minutes
            )
        )

        return {

            "message": GENERIC_MESSAGE,

            "challenge_id": str(uuid.uuid4()),

            "expires_at": expires_at.isoformat(),

            "expires_in": (
                config.ttl_minutes * 60
            ),

            "resend_after": (
                config.resend_seconds
            ),

        }

    return {

        "message": GENERIC_MESSAGE,

        "challenge_id": result[
            "challenge_id"
        ],

        "expires_at": result[
            "expires_at"
        ],

        "expires_in": result[
            "expires_in"
        ],

        "resend_after": result[
            "resend_after"
        ],

    }


# ==========================================
# REQUEST PASSWORD RESET OTP
# ==========================================

def request_password_reset(data):

    if not isinstance(data, dict):

        raise PasswordRecoveryError(
            "Dữ liệu yêu cầu không hợp lệ."
        )

    email = normalize_gmail(
        data.get("email")
    )

    try:

        user = find_recovery_user(email)

        if user is None:

            db.session.rollback()

            return generic_response()

        user_id = user.id

        db.session.rollback()

        result = request_otp(

            email=email,

            purpose=PURPOSE_PASSWORD_RESET,

            user_id=user_id,

        )

        return generic_response(result)

    except OTPError:

        db.session.rollback()

        # Do not disclose whether an account
        # exists, is verified or is disabled.

        return generic_response()

    except Exception:

        db.session.rollback()

        raise


# ==========================================
# RESET PASSWORD USING OTP
# ==========================================

def reset_password_with_otp(data):

    if not isinstance(data, dict):

        raise PasswordRecoveryError(
            "Dữ liệu yêu cầu không hợp lệ."
        )

    email = normalize_gmail(
        data.get("email")
    )

    password = validate_new_password(
        data.get("new_password")
    )

    challenge_id = data.get(
        "challenge_id"
    )

    code = data.get("otp")

    if (
        not isinstance(challenge_id, str)
        or not isinstance(code, str)
    ):

        raise PasswordRecoveryError(
            "Vui lòng cung cấp mã OTP hợp lệ."
        )

    # ======================================
    # UPDATE PASSWORD IN SAME TRANSACTION
    # ======================================

    def update_account(record):

        user = db.session.execute(
            select(User)
            .where(
                User.id == record.user_id
            )
            .with_for_update()
        ).scalar_one_or_none()

        if (
            user is None
            or not user.is_active
            or not user.email_verified
            or not user.password_hash
            or user.token_version
                != record.token_version
            or normalize_gmail(user.email)
                != email
        ):

            raise PasswordRecoveryError(
                "Yêu cầu khôi phục không hợp lệ."
            )

        matches = find_gmail_users(email)

        if (
            len(matches) != 1
            or matches[0].id != user.id
        ):

            raise PasswordRecoveryError(
                "Yêu cầu khôi phục không hợp lệ."
            )

        # Store only the password hash.

        user.set_password(password)

        # Revoke all previously issued JWTs.

        user.revoke_sessions()

        now = utc_now()

        # Invalidate any remaining password
        # recovery OTPs for this account.

        db.session.execute(
            update(OTPVerification)
            .where(
                OTPVerification.user_id
                    == user.id,

                OTPVerification.purpose
                    == PURPOSE_PASSWORD_RESET,

                OTPVerification.id
                    != record.id,

                OTPVerification.consumed_at
                    .is_(None),

                OTPVerification.invalidated_at
                    .is_(None),
            )
            .values(
                invalidated_at=now
            )
        )

        db.session.flush()

        return {

            "message": (
                "Đặt lại mật khẩu thành công. "
                "Vui lòng đăng nhập bằng mật khẩu mới."
            ),

        }

    return verify_otp(

        email=email,

        purpose=PURPOSE_PASSWORD_RESET,

        challenge_id=challenge_id,

        code=code,

        on_verified=update_account,

    )
