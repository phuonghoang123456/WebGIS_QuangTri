
import re

from sqlalchemy import select, func

from backend.extensions import db

from backend.models.user import User, utc_now

from backend.services.otp_service import (
    OTPError,
    normalize_gmail,
    lock_email,
    request_otp,
    verify_otp,
    PURPOSE_REGISTER,
)


class RegistrationError(RuntimeError):

    def __init__(self, message, status=400):

        super().__init__(message)

        self.status = status


# ==========================================
# VALIDATE REGISTRATION DATA
# ==========================================

def validate_registration_data(data):

    if not isinstance(data, dict):

        raise RegistrationError(
            "Dữ liệu đăng ký không hợp lệ."
        )

    username = data.get("username")

    password = data.get("password")

    email = data.get("email")

    if not isinstance(username, str):

        raise RegistrationError(
            "Tên đăng nhập không hợp lệ."
        )

    username = username.strip()

    if not re.fullmatch(
        r"[A-Za-z0-9_]{3,50}",
        username,
    ):

        raise RegistrationError(
            "Tên đăng nhập phải có 3-50 ký tự, "
            "gồm chữ, số và dấu gạch dưới."
        )

    if (
        not isinstance(password, str)
        or not 12 <= len(password) <= 128
    ):

        raise RegistrationError(
            "Mật khẩu phải có 12-128 ký tự."
        )

    email = normalize_gmail(email)

    return username, email, password


# ==========================================
# FIND GMAIL ACCOUNT
# ==========================================

def find_gmail_users(email):

    email = normalize_gmail(email)

    # Normalize existing Gmail addresses in SQL.
    # Do not modify existing accounts.

    local_part = func.split_part(
        func.lower(User.email),
        "@",
        1,
    )

    without_alias = func.split_part(
        local_part,
        "+",
        1,
    )

    canonical_local = func.replace(
        without_alias,
        ".",
        "",
    )

    domain = func.split_part(
        func.lower(User.email),
        "@",
        2,
    )

    target_local = email.split("@", 1)[0]

    return db.session.execute(
        select(User)
        .where(
            domain.in_(
                ("gmail.com", "googlemail.com")
            ),
            canonical_local == target_local,
        )
        .order_by(User.id)
    ).scalars().all()


# ==========================================
# CHECK DUPLICATE USERNAME
# ==========================================

def ensure_username_available(username):

    existing = db.session.execute(
        select(User.id)
        .where(User.username == username)
        .limit(1)
    ).scalar_one_or_none()

    if existing is not None:

        raise RegistrationError(
            "Tên đăng nhập đã tồn tại.",
            409,
        )


# ==========================================
# REQUEST REGISTRATION OTP
# ==========================================

def request_registration_otp(data):

    username, email, _ = (
        validate_registration_data(data)
    )

    ensure_username_available(username)

    # End the read-only transaction before
    # the OTP service starts its transaction.

    db.session.rollback()

    # The OTP request does not create a user.
    # Account existence is checked after
    # mailbox ownership has been demonstrated.

    return request_otp(
        email=email,
        purpose=PURPOSE_REGISTER,
    )


# ==========================================
# COMPLETE REGISTRATION
# ==========================================

def complete_registration(data):

    username, email, password = (
        validate_registration_data(data)
    )

    challenge_id = data.get("challenge_id")

    code = data.get("otp")

    if not isinstance(challenge_id, str):

        raise RegistrationError(
            "Vui lòng yêu cầu mã OTP trước."
        )

    if not isinstance(code, str):

        raise RegistrationError(
            "Vui lòng nhập mã OTP."
        )

    def create_verified_user(record):

        # verify_otp already holds the
        # transaction lock for this mailbox.

        ensure_username_available(username)

        if find_gmail_users(email):

            raise RegistrationError(
                "Gmail này đã được sử dụng. "
                "Vui lòng đăng nhập tài khoản cũ.",
                409,
            )

        user = User(
            username=username,
            email=email,
            role="USER",
            is_active=True,
            email_verified=True,
            email_verified_at=utc_now(),
        )

        user.set_password(password)

        db.session.add(user)

        db.session.flush()

        return user.to_dict()

    # OTP consumption and user creation
    # must succeed in the same transaction.

    return verify_otp(
        email=email,
        purpose=PURPOSE_REGISTER,
        challenge_id=challenge_id,
        code=code,
        on_verified=create_verified_user,
    )


# ==========================================
# EXISTING ACCOUNT VERIFICATION
# ==========================================

def authenticate_existing_user(data):

    if not isinstance(data, dict):

        raise RegistrationError(
            "Dữ liệu không hợp lệ."
        )

    email = data.get("email")

    password = data.get("password")

    if (
        not isinstance(email, str)
        or not isinstance(password, str)
        or len(password) > 128
    ):

        raise RegistrationError(
            "Email hoặc mật khẩu không đúng.",
            401,
        )

    user = User.query.filter_by(
        email=email.strip().lower()
    ).first()

    if (
        user is None
        or user.role != "USER"
        or not user.is_active
        or not user.check_password(password)
    ):

        raise RegistrationError(
            "Email hoặc mật khẩu không đúng.",
            401,
        )

    return user


def request_existing_user_otp(data):

    user = authenticate_existing_user(data)

    if user.email_verified:

        raise RegistrationError(
            "Tài khoản đã xác minh Gmail."
        )

    email = normalize_gmail(user.email)

    matches = find_gmail_users(email)

    if (
        len(matches) != 1
        or matches[0].id != user.id
    ):

        raise RegistrationError(
            "Tài khoản cần được quản trị viên hỗ trợ.",
            409,
        )

    db.session.rollback()

    return request_otp(
        email=email,
        purpose=PURPOSE_REGISTER,
    )


def verify_existing_user(data):

    user = authenticate_existing_user(data)

    if user.email_verified:

        raise RegistrationError(
            "Tài khoản đã xác minh Gmail."
        )

    user_id = user.id

    version = user.token_version

    email = normalize_gmail(user.email)

    password = data.get("password")

    db.session.rollback()

    def mark_verified(record):

        account = db.session.execute(
            select(User)
            .where(User.id == user_id)
            .with_for_update()
        ).scalar_one_or_none()

        if (
            account is None
            or account.role != "USER"
            or not account.is_active
            or account.email_verified
            or account.token_version != version
            or normalize_gmail(account.email) != email
            or not account.check_password(password)
        ):

            raise RegistrationError(
                "Yêu cầu xác minh không hợp lệ.",
                401,
            )

        matches = find_gmail_users(email)

        if (
            len(matches) != 1
            or matches[0].id != account.id
        ):

            raise RegistrationError(
                "Tài khoản cần được quản trị viên hỗ trợ.",
                409,
            )

        account.email_verified = True

        account.email_verified_at = utc_now()

        account.revoke_sessions()

        db.session.flush()

        return account.to_dict()

    return verify_otp(
        email=email,
        purpose=PURPOSE_REGISTER,
        challenge_id=data.get("challenge_id"),
        code=data.get("otp"),
        on_verified=mark_verified,
    )
