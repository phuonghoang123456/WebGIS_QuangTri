
import click

from sqlalchemy import select, update

from flask.cli import with_appcontext

from backend.extensions import db

from backend.models.user import User, utc_now

from backend.models.otp_verification import (
    OTPVerification,
)

from backend.services.otp_service import (
    PURPOSE_PASSWORD_RESET,
)


def register_recovery_commands(app):

    @app.cli.command(
        "recover-admin-password"
    )

    @click.option(
        "--username",
        prompt="Admin username",
        required=True,
    )

    @with_appcontext

    def recover_admin_password(username):

        username = username.strip()

        try:

            user = db.session.execute(
                select(User)
                .where(
                    User.username == username,
                    User.role == "ADMIN",
                )
                .with_for_update()
            ).scalar_one_or_none()

            if user is None:

                raise click.ClickException(
                    "Admin account not found."
                )

            if not user.is_active:

                raise click.ClickException(
                    "Admin account is disabled."
                )

            if not user.password_hash:

                raise click.ClickException(
                    "Admin has no local password."
                )

            password = click.prompt(

                "New admin password",

                hide_input=True,

                confirmation_prompt=True,

                type=str,

            )

            if not 12 <= len(password) <= 128:

                raise click.ClickException(
                    "Password must contain "
                    "12-128 characters."
                )

            click.confirm(

                "Reset this administrator password "
                "and revoke existing sessions?",

                abort=True,

            )

            user.set_password(password)

            user.revoke_sessions()

            db.session.execute(
                update(OTPVerification)
                .where(
                    OTPVerification.user_id
                        == user.id,

                    OTPVerification.purpose
                        == PURPOSE_PASSWORD_RESET,

                    OTPVerification.consumed_at
                        .is_(None),

                    OTPVerification.invalidated_at
                        .is_(None),
                )
                .values(
                    invalidated_at=utc_now()
                )
            )

            db.session.commit()

            click.echo("=" * 50)

            click.echo(
                "ADMIN_PASSWORD_RECOVERY: SUCCESS"
            )

            click.echo(
                "Existing sessions revoked."
            )

            click.echo("=" * 50)

        except click.ClickException:

            db.session.rollback()

            raise

        except click.Abort:

            db.session.rollback()

            raise

        except Exception:

            db.session.rollback()

            raise click.ClickException(
                "Unable to recover admin password."
            ) from None
