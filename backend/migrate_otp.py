
from flask import Flask
from sqlalchemy import inspect, text

from backend.config import get_config
from backend.extensions import db
from backend.models.user import User
from backend.models.otp_verification import OTPVerification


def create_migration_app():
    app = Flask(__name__)
    app.config.update(get_config())
    db.init_app(app)
    return app


def migrate_database():

    print("=" * 60)
    print("WEBGIS QUANG TRI - OTP DATABASE VERIFICATION")
    print("=" * 60)

    app = create_migration_app()

    with app.app_context():

        with db.engine.connect() as conn:

            info = conn.execute(text("""
                SELECT
                    current_database() AS database_name,
                    current_user AS database_user
            """)).mappings().one()

            print("DATABASE:", info["database_name"])
            print("DATABASE_USER:", info["database_user"])
            print("[OK] PostgreSQL connection")

            inspector = inspect(conn)

            # CHECK USERS TABLE

            columns = {
                col["name"]
                for col in inspector.get_columns(
                    "users",
                    schema="public"
                )
            }

            for column in [
                "email_verified",
                "email_verified_at"
            ]:

                if column not in columns:
                    raise RuntimeError(
                        f"Missing column: {column}"
                    )

                print(f"[OK] users.{column}")

                for permission in ["SELECT", "INSERT", "UPDATE"]:

                    allowed = conn.execute(
                        text("""
                            SELECT has_column_privilege(
                                current_user,
                                'public.users',
                                :column,
                                :permission
                            )
                        """),
                        {
                            "column": column,
                            "permission": permission
                        }
                    ).scalar_one()

                    if not allowed:
                        raise RuntimeError(
                            f"Missing users.{column} "
                            f"permission: {permission}"
                        )

            # CHECK OTP TABLE

            if not inspector.has_table(
                "otp_verifications",
                schema="public"
            ):
                raise RuntimeError(
                    "OTP table does not exist"
                )

            print("[OK] otp_verifications table")

            otp_columns = {
                col["name"]
                for col in inspector.get_columns(
                    "otp_verifications",
                    schema="public"
                )
            }

            expected_columns = {
                col.name
                for col in OTPVerification.__table__.columns
            }

            missing_columns = expected_columns - otp_columns

            if missing_columns:
                raise RuntimeError(
                    f"Missing OTP columns: {missing_columns}"
                )

            print("[OK] OTP table columns")

            # CHECK UNIQUE INDEX

            indexes = inspector.get_indexes(
                "otp_verifications",
                schema="public"
            )

            if not any(
                index["name"] == "uq_otp_active_email_purpose"
                and index.get("unique")
                for index in indexes
            ):
                raise RuntimeError(
                    "OTP unique index is missing"
                )

            print("[OK] OTP unique index")

            # CHECK BACKEND PERMISSIONS

            for permission in [
                "SELECT",
                "INSERT",
                "UPDATE",
                "DELETE"
            ]:

                allowed = conn.execute(
                    text("""
                        SELECT has_table_privilege(
                            current_user,
                            'public.otp_verifications',
                            :permission
                        )
                    """),
                    {"permission": permission}
                ).scalar_one()

                if not allowed:
                    raise RuntimeError(
                        f"Missing permission: {permission}"
                    )

                print(f"[OK] OTP permission: {permission}")

            # CHECK EXISTING ACCOUNTS

            users = conn.execute(text("""
                SELECT COUNT(*)
                FROM public.users
            """)).scalar_one()

            admins = conn.execute(text("""
                SELECT COUNT(*)
                FROM public.users
                WHERE role = 'ADMIN'
            """)).scalar_one()

            normal_users = conn.execute(text("""
                SELECT COUNT(*)
                FROM public.users
                WHERE role = 'USER'
            """)).scalar_one()

            total_otp = conn.execute(text("""
                SELECT COUNT(*)
                FROM public.otp_verifications
            """)).scalar_one()

            print("=" * 60)
            print("TOTAL_USERS:", users)
            print("TOTAL_ADMINS:", admins)
            print("TOTAL_NORMAL_USERS:", normal_users)
            print("TOTAL_OTP:", total_otp)
            print("=" * 60)
            print("OTP_DATABASE_VERIFICATION: SUCCESS")
            print("=" * 60)


if __name__ == "__main__":

    try:
        migrate_database()

    except Exception as error:

        print("=" * 60)
        print("OTP_DATABASE_VERIFICATION: FAILED")
        print("ERROR_TYPE:", type(error).__name__)

        original = getattr(error, "orig", None)

        if original is not None:
            print("DATABASE_ERROR:", str(original))
            print(
                "SQLSTATE:",
                getattr(original, "sqlstate", None)
            )
        else:
            print("ERROR:", str(error))

        print("=" * 60)

        raise SystemExit(1)
