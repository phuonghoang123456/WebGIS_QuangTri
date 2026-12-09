
import re
import hmac
import uuid
import hashlib
import secrets

from datetime import timedelta

from sqlalchemy import text, select, func, update

from backend.extensions import db
from backend.models.user import User, utc_now

from backend.models.otp_verification import (
    OTPVerification,
)

from backend.services.otp_config import (
    get_otp_config,
)

from backend.services.otp_mail_service import (
    send_otp_email,
    OTPMailError,
)


# ==========================================
# CONSTANTS
# ==========================================

PURPOSE_REGISTER = "register"

PURPOSE_PASSWORD_RESET = "password_reset"

VALID_PURPOSES = {
    PURPOSE_REGISTER,
    PURPOSE_PASSWORD_RESET,
}


class OTPError(RuntimeError):
    pass


# ==========================================
# VALIDATE GMAIL
# ==========================================

def normalize_gmail(email):

    if not isinstance(email, str):

        raise OTPError(
            "Địa chỉ Gmail không hợp lệ."
        )

    email = email.strip().lower()

    if len(email) > 254:

        raise OTPError(
            "Địa chỉ Gmail không hợp lệ."
        )

    pattern = (
        r"[a-z0-9]+"
        r"(?:\.[a-z0-9]+)*"
        r"(?:\+[a-z0-9._-]+)?"
        r"@gmail\.com"
    )

    if not re.fullmatch(pattern, email):

        raise OTPError(
            "Vui lòng sử dụng địa chỉ @gmail.com."
        )

    # Gmail ignores dots and plus aliases.
    # Normalize them to prevent OTP limit bypass.

    local_part = email.split("@", 1)[0]

    local_part = local_part.split("+", 1)[0]

    local_part = local_part.replace(".", "")

    return local_part + "@gmail.com"


def validate_purpose(purpose):

    if purpose not in VALID_PURPOSES:

        raise OTPError(
            "Mục đích OTP không hợp lệ."
        )


# ==========================================
# GENERATE OTP
# ==========================================

def generate_otp(length=6):

    return "".join(
        secrets.choice("0123456789")
        for _ in range(length)
    )


# ==========================================
# HASH OTP WITH HMAC-SHA256
# ==========================================

def hash_otp(
    challenge_id,
    email,
    purpose,
    code,
    secret_key,
):

    payload = (
        f"{challenge_id}:"
        f"{email}:"
        f"{purpose}:"
        f"{code}"
    ).encode("utf-8")

    return hmac.new(
        secret_key.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()


# ==========================================
# POSTGRESQL TRANSACTION LOCK
# ==========================================

def lock_email(email):

    # Serialize OTP operations for one mailbox,
    # including concurrent requests.

    db.session.execute(
        text("""
            SELECT pg_advisory_xact_lock(
                hashtextextended(:lock_key, 0)
            )
        """),
        {
            "lock_key": "webgis-otp:" + email
        },
    )


# ==========================================
# REQUEST OTP
# ==========================================

def request_otp(
    email,
    purpose,
    user_id=None,
):

    """
    Owns its database transaction.

    Do not call with unrelated pending database
    changes in the current session.
    """

    config = get_otp_config()

    email = normalize_gmail(email)

    validate_purpose(purpose)

    token_version = None

    try:

        lock_email(email)

        now = utc_now()

        # ==================================
        # VALIDATE ACCOUNT FOR RESET
        # ==================================

        if purpose == PURPOSE_PASSWORD_RESET:

            if user_id is None:

                raise OTPError(
                    "Yêu cầu OTP không hợp lệ."
                )

            user = db.session.execute(
                select(User)
                .where(User.id == user_id)
                .with_for_update()
            ).scalar_one_or_none()

            if (
                user is None
                or not user.is_active
                or not user.email_verified
                or not user.password_hash
                or normalize_gmail(user.email) != email
            ):

                raise OTPError(
                    "Yêu cầu OTP không hợp lệ."
                )

            token_version = user.token_version

        elif user_id is not None:

            # Existing account verification will
            # require a separate authenticated flow.

            raise OTPError(
                "Yêu cầu OTP không hợp lệ."
            )

        # ==================================
        # CHECK RESEND COOLDOWN
        # ==================================

        latest = db.session.execute(
            select(OTPVerification)
            .where(
                OTPVerification.email == email
            )
            .order_by(
                OTPVerification.created_at.desc()
            )
            .limit(1)
        ).scalar_one_or_none()

        if latest is not None:

            elapsed = (
                now - latest.created_at
            ).total_seconds()

            if elapsed < config.resend_seconds:

                remaining = max(
                    1,
                    int(
                        config.resend_seconds
                        - elapsed
                        + 0.999
                    ),
                )

                raise OTPError(
                    f"Vui lòng chờ {remaining} giây "
                    "trước khi gửi lại mã OTP."
                )

        # ==================================
        # CHECK HOURLY SEND LIMIT
        # ==================================

        hour_ago = now - timedelta(hours=1)

        total_requests = db.session.execute(
            select(func.count())
            .select_from(OTPVerification)
            .where(
                OTPVerification.email == email,
                OTPVerification.created_at >= hour_ago,
            )
        ).scalar_one()

        if (
            total_requests
            >= config.max_sends_per_hour
        ):

            raise OTPError(
                "Bạn đã vượt quá giới hạn gửi OTP. "
                "Vui lòng thử lại sau."
            )

        # ==================================
        # INVALIDATE PREVIOUS OTP
        # ==================================

        db.session.execute(
            update(OTPVerification)
            .where(
                OTPVerification.email == email,
                OTPVerification.purpose == purpose,
                OTPVerification.consumed_at.is_(None),
                OTPVerification.invalidated_at.is_(None),
            )
            .values(
                invalidated_at=now
            )
        )

        # ==================================
        # CREATE NEW OTP
        # ==================================

        challenge_id = str(uuid.uuid4())

        code = generate_otp(
            config.length
        )

        code_hash = hash_otp(
            challenge_id,
            email,
            purpose,
            code,
            config.secret_key,
        )

        expires_at = now + timedelta(
            minutes=config.ttl_minutes
        )

        record = OTPVerification(

            id=challenge_id,

            user_id=user_id,

            email=email,

            purpose=purpose,

            code_hash=code_hash,

            attempts=0,

            max_attempts=config.max_attempts,

            token_version=token_version,

            created_at=now,

            expires_at=expires_at,

        )

        db.session.add(record)

        # Commit before contacting Gmail.
        # Failed send attempts also count toward
        # the hourly request limit.

        db.session.commit()

    except Exception:

        db.session.rollback()

        raise

    # ======================================
    # SEND REAL EMAIL
    # ======================================

    try:

        send_otp_email(
            email=email,
            code=code,
            purpose=purpose,
            ttl_minutes=config.ttl_minutes,
        )

    except OTPMailError:

        try:

            lock_email(email)

            db.session.execute(
                update(OTPVerification)
                .where(
                    OTPVerification.id == challenge_id,
                    OTPVerification.consumed_at.is_(None),
                )
                .values(
                    invalidated_at=utc_now()
                )
            )

            db.session.commit()

        except Exception:

            db.session.rollback()

            raise

        raise OTPError(
            "Không thể gửi mã OTP. "
            "Vui lòng thử lại sau."
        ) from None

    # ======================================
    # MARK OTP AS SENT
    # ======================================

    try:

        lock_email(email)

        result = db.session.execute(
            update(OTPVerification)
            .where(
                OTPVerification.id == challenge_id,
                OTPVerification.invalidated_at.is_(None),
                OTPVerification.consumed_at.is_(None),
                OTPVerification.expires_at > utc_now(),
            )
            .values(
                sent_at=utc_now()
            )
        )

        if result.rowcount != 1:

            db.session.rollback()

            raise OTPError(
                "Mã OTP không còn hiệu lực."
            )

        db.session.commit()

    except Exception:

        db.session.rollback()

        raise

    # Never return the raw OTP.

    return {

        "challenge_id": challenge_id,

        "expires_at": expires_at.isoformat(),

        "expires_in": max(
            0,
            int(
                (expires_at - utc_now())
                .total_seconds()
            ),
        ),

        "resend_after": config.resend_seconds,

        "message": (
            "Mã OTP đã được gửi."
        ),

    }


# ==========================================
# VERIFY AND CONSUME OTP
# ==========================================

def verify_otp(
    email,
    purpose,
    challenge_id,
    code,
    on_verified,
):

    """
    Verify OTP and consume it once.

    on_verified(record) must perform the authorized
    account operation in the same transaction.

    The callback must not commit or rollback.

    This service owns the database transaction.
    """

    config = get_otp_config()

    email = normalize_gmail(email)

    validate_purpose(purpose)

    invalid_message = (
        "Mã OTP không hợp lệ hoặc đã hết hạn."
    )

    if not callable(on_verified):

        raise TypeError(
            "on_verified callback is required."
        )

    if (
        not isinstance(code, str)
        or not re.fullmatch(
            rf"[0-9]{{{config.length}}}",
            code,
        )
    ):

        raise OTPError(
            invalid_message
        )

    try:

        challenge_id = str(
            uuid.UUID(str(challenge_id))
        )

    except (ValueError, TypeError):

        raise OTPError(
            invalid_message
        ) from None

    try:

        lock_email(email)

        record = db.session.execute(
            select(OTPVerification)
            .where(
                OTPVerification.id == challenge_id,
                OTPVerification.email == email,
                OTPVerification.purpose == purpose,
            )
            .with_for_update()
        ).scalar_one_or_none()

        now = utc_now()

        # ==================================
        # CHECK OTP STATUS
        # ==================================

        if (
            record is None
            or record.sent_at is None
            or record.consumed_at is not None
            or record.invalidated_at is not None
            or record.expires_at <= now
            or record.attempts >= record.max_attempts
        ):

            raise OTPError(
                invalid_message
            )

        # ==================================
        # COMPARE HMAC
        # ==================================

        expected_hash = hash_otp(
            record.id,
            record.email,
            record.purpose,
            code,
            config.secret_key,
        )

        if not hmac.compare_digest(
            record.code_hash,
            expected_hash,
        ):

            record.attempts += 1

            if (
                record.attempts
                >= record.max_attempts
            ):

                record.invalidated_at = now

            # Persist failed attempts.

            db.session.commit()

            raise OTPError(
                invalid_message
            )

        # ==================================
        # CHECK RESET ACCOUNT AGAIN
        # ==================================

        if purpose == PURPOSE_PASSWORD_RESET:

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
                or user.token_version != record.token_version
                or normalize_gmail(user.email) != email
            ):

                record.invalidated_at = now

                db.session.commit()

                raise OTPError(
                    invalid_message
                )

        # ==================================
        # CONSUME OTP AND COMPLETE ACTION
        # ==================================

        record.consumed_at = now

        result = on_verified(record)

        db.session.commit()

        return result

    except Exception:

        db.session.rollback()

        raise
