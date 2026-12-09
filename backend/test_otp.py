
from getpass import getpass

from sqlalchemy import select

from backend.extensions import db

from backend.migrate_otp import (
    create_migration_app,
)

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

    PURPOSE_REGISTER,

)


def test_otp():

    print("=" * 60)
    print("WEBGIS QUANG TRI - OTP SERVICE TEST")
    print("=" * 60)

    app = create_migration_app()

    with app.app_context():

        # ==================================
        # CHECK CONFIGURATION
        # ==================================

        config = get_otp_config()

        print("[OK] OTP configuration")

        print("OTP_LENGTH:", config.length)

        print(
            "OTP_TTL_MINUTES:",
            config.ttl_minutes,
        )

        print(
            "OTP_RESEND_SECONDS:",
            config.resend_seconds,
        )

        print(
            "OTP_MAX_ATTEMPTS:",
            config.max_attempts,
        )

        print(
            "OTP_MAX_SENDS_PER_HOUR:",
            config.max_sends_per_hour,
        )

        print("=" * 60)

        # ==================================
        # INPUT EMAIL
        # ==================================

        email = input(
            "Nhap Gmail nhan OTP: "
        ).strip()

        email = normalize_gmail(email)

        print("[OK] Gmail format")

        # ==================================
        # REQUEST OTP
        # ==================================

        print("Dang gui OTP qua Gmail SMTP...")

        result = request_otp(

            email=email,

            purpose=PURPOSE_REGISTER,

        )

        challenge_id = result[
            "challenge_id"
        ]

        print("[OK] SMTP accepted email")

        print("CHALLENGE_ID:", challenge_id)

        print(
            "EXPIRES_IN:",
            result["expires_in"],
            "seconds",
        )

        print("=" * 60)

        # ==================================
        # CHECK DATABASE RECORD
        # ==================================

        record = db.session.get(
            OTPVerification,
            challenge_id,
        )

        if record is None:

            raise RuntimeError(
                "OTP record not found."
            )

        if len(record.code_hash) != 64:

            raise RuntimeError(
                "Invalid OTP hash format."
            )

        if record.sent_at is None:

            raise RuntimeError(
                "OTP was not marked as sent."
            )

        print("[OK] OTP saved in PostgreSQL")

        print("[OK] OTP HMAC format")

        db.session.rollback()

        # ==================================
        # TEST RESEND COOLDOWN
        # ==================================

        try:

            request_otp(
                email=email,
                purpose=PURPOSE_REGISTER,
            )

        except OTPError as error:

            if "Vui lòng chờ" not in str(error):

                raise

            print("[OK] Resend cooldown")

        else:

            raise RuntimeError(
                "Resend cooldown failed."
            )

        print("=" * 60)

        # ==================================
        # ENTER REAL OTP
        # ==================================

        print(
            "Mo Gmail va kiem tra ma OTP."
        )

        code = getpass(
            "Nhap ma OTP nhan duoc: "
        ).strip()

        # The test does not create an account.
        # It only consumes the test OTP.

        verify_otp(

            email=email,

            purpose=PURPOSE_REGISTER,

            challenge_id=challenge_id,

            code=code,

            on_verified=lambda record: True,

        )

        print("[OK] OTP verification")

        # ==================================
        # TEST OTP REUSE
        # ==================================

        try:

            verify_otp(

                email=email,

                purpose=PURPOSE_REGISTER,

                challenge_id=challenge_id,

                code=code,

                on_verified=lambda record: True,

            )

        except OTPError:

            print("[OK] OTP reuse blocked")

        else:

            raise RuntimeError(
                "OTP reuse was not blocked."
            )

        # ==================================
        # FINAL DATABASE CHECK
        # ==================================

        record = db.session.execute(
            select(OTPVerification)
            .where(
                OTPVerification.id == challenge_id
            )
        ).scalar_one()

        if record.consumed_at is None:

            raise RuntimeError(
                "OTP consumption was not saved."
            )

        print("[OK] OTP consumed in database")

        db.session.rollback()

        print("=" * 60)

        print("OTP_SERVICE_TEST: SUCCESS")

        print("=" * 60)


if __name__ == "__main__":

    try:

        test_otp()

    except OTPError as error:

        print("=" * 60)

        print("OTP_SERVICE_TEST: FAILED")

        print("ERROR:", str(error))

        print("=" * 60)

        raise SystemExit(1)

    except Exception as error:

        print("=" * 60)

        print("OTP_SERVICE_TEST: FAILED")

        print(
            "ERROR_TYPE:",
            type(error).__name__,
        )

        if isinstance(error, RuntimeError):

            print("ERROR:", str(error))

        print("=" * 60)

        raise SystemExit(1)
