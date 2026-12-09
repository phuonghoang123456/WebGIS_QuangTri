"""TLS SMTP delivery and a durable queue worker; never log recipients or tokens."""
import hashlib
import re
import secrets
import smtplib
import ssl
import time
from datetime import timedelta
from email.message import EmailMessage

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import SQLAlchemyError

from backend.config import validate_origin
from backend.extensions import db
from backend.models.password_reset import PasswordResetMailRequest, PasswordResetToken
from backend.models.user import User, utc_now

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
MAX_ATTEMPTS = 3
LEASE_MINUTES = 5


def smtp_ready():
    config = current_app.config
    try:
        validate_origin(
            config.get("FRONTEND_URL", ""), production=config.get("PRODUCTION", False)
        )
    except RuntimeError:
        return False
    sender = config.get("SMTP_FROM_EMAIL", "")
    return bool(
        config.get("SMTP_HOST")
        and isinstance(sender, str)
        and len(sender) <= 254
        and EMAIL_PATTERN.fullmatch(sender)
        and (bool(config.get("SMTP_USE_SSL")) != bool(config.get("SMTP_USE_TLS", True)))
        and (bool(config.get("SMTP_USERNAME")) == bool(config.get("SMTP_PASSWORD")))
    )


def token_digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def send_reset_email(recipient, token, expires_minutes):
    """The URL origin is administrator configured, never copied from request Host."""
    if not smtp_ready():
        raise RuntimeError("SMTP chưa được cấu hình.")
    config = current_app.config
    base_url = validate_origin(
        config["FRONTEND_URL"], production=config.get("PRODUCTION", False)
    )
    # URL fragments are not sent to web servers or in Referer headers.
    reset_url = f"{base_url}/reset-password#token={token}"
    message = EmailMessage()
    message["From"] = config["SMTP_FROM_EMAIL"]
    message["To"] = recipient
    message["Subject"] = "WebGIS Quảng Trị — Đặt lại mật khẩu"
    message.set_content(
        "Bạn đã yêu cầu đặt lại mật khẩu WebGIS Quảng Trị.\n\n"
        f"Mở liên kết sau trong vòng {expires_minutes} phút:\n{reset_url}\n\n"
        "Liên kết chỉ dùng được một lần. Nếu bạn không yêu cầu, hãy bỏ qua email này.\n"
        "Mật khẩu và các phiên hiện tại chưa thay đổi cho đến khi bạn hoàn tất đặt lại.\n"
    )
    _send_smtp(message)


def send_password_changed_email(recipient):
    if not smtp_ready():
        raise RuntimeError("SMTP chưa được cấu hình.")
    message = EmailMessage()
    message["From"] = current_app.config["SMTP_FROM_EMAIL"]
    message["To"] = recipient
    message["Subject"] = "WebGIS Quảng Trị — Mật khẩu vừa được thay đổi"
    message.set_content(
        "Mật khẩu tài khoản WebGIS Quảng Trị của bạn vừa được đặt lại.\n"
        "Các phiên đăng nhập cũ đã bị thu hồi.\n\n"
        "Nếu bạn không thực hiện thay đổi này, hãy liên hệ quản trị viên ngay.\n"
        "Email này không chứa mật khẩu hoặc liên kết đăng nhập.\n"
    )
    _send_smtp(message)


def _send_smtp(message):
    config = current_app.config
    context = ssl.create_default_context()
    options = {
        "host": config["SMTP_HOST"],
        "port": config.get("SMTP_PORT", 587),
        "timeout": config.get("SMTP_TIMEOUT_SECONDS", 10),
    }
    if config.get("SMTP_USE_SSL"):
        connection = smtplib.SMTP_SSL(context=context, **options)
    else:
        connection = smtplib.SMTP(**options)
    with connection as smtp:
        if not config.get("SMTP_USE_SSL"):
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.ehlo()
        if config.get("SMTP_USERNAME"):
            smtp.login(config["SMTP_USERNAME"], config["SMTP_PASSWORD"])
        smtp.send_message(message)


def _finish(job, status, now):
    job.status = status
    job.email = None
    job.completed_at = now


def _claim_request():
    now = utc_now()
    job = db.session.execute(
        select(PasswordResetMailRequest)
        .where(or_(
            and_(
                PasswordResetMailRequest.status == "pending",
                PasswordResetMailRequest.available_at <= now,
            ),
            and_(
                PasswordResetMailRequest.status == "processing",
                PasswordResetMailRequest.claimed_at < now - timedelta(minutes=LEASE_MINUTES),
            ),
        ))
        .order_by(PasswordResetMailRequest.created_at, PasswordResetMailRequest.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    ).scalar_one_or_none()
    if job is None:
        db.session.rollback()
        return None
    job_id = job.id
    job.status = "processing"
    job.claimed_at = now
    job.attempts += 1
    db.session.commit()
    return job_id


def process_one_mail_request():
    """Return None if queue empty, otherwise a non-sensitive outcome label."""
    if not smtp_ready():
        raise RuntimeError("SMTP chưa được cấu hình.")
    job_id = _claim_request()
    if job_id is None:
        return None
    job = db.session.get(PasswordResetMailRequest, job_id)
    recipient = job.email
    now = utc_now()
    expires = job.expires_at
    # SQLite drops TZ metadata in local tests; PostgreSQL keeps it.
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=now.tzinfo)
    if not recipient or expires <= now or job.attempts > MAX_ATTEMPTS:
        _finish(job, "failed", now)
        db.session.commit()
        return "discarded"

    user = db.session.execute(
        select(User).where(User.email == recipient).with_for_update()
    ).scalar_one_or_none()
    # Lock order is consistently User -> MailRequest -> ResetToken.
    job = db.session.execute(
        select(PasswordResetMailRequest)
        .where(PasswordResetMailRequest.id == job_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).scalar_one()
    if job.status != "processing" or job.email != recipient:
        db.session.rollback()
        return "cancelled"
    if user is None or (job.kind == "reset" and (not user.is_active or not user.password_hash)):
        _finish(job, "complete", now)
        db.session.commit()
        return "discarded"

    raw_token = None
    digest = None
    job_kind = job.kind
    ttl = current_app.config.get("PASSWORD_RESET_TTL_MINUTES", 20)
    if job_kind == "reset":
        raw_token = secrets.token_urlsafe(32)
        digest = token_digest(raw_token)
        db.session.add(PasswordResetToken(
            token_hash=digest,
            user_id=user.id,
            token_version=user.token_version,
            expires_at=now + timedelta(minutes=ttl),
        ))
    # Persist the hash before mail delivery. Only this function holds the raw
    # token; a retry after interruption generates a different credential.
    db.session.commit()

    try:
        if job_kind == "reset":
            send_reset_email(recipient, raw_token, ttl)
        else:
            send_password_changed_email(recipient)
    except (smtplib.SMTPException, OSError, RuntimeError, ValueError):
        db.session.rollback()
        if digest is not None:
            db.session.execute(
                update(PasswordResetToken)
                .where(PasswordResetToken.token_hash == digest, PasswordResetToken.used_at.is_(None))
                .values(used_at=utc_now())
            )
        job = db.session.execute(
            select(PasswordResetMailRequest)
            .where(PasswordResetMailRequest.id == job_id)
            .with_for_update()
        ).scalar_one()
        if job.status == "processing":
            if job.attempts >= MAX_ATTEMPTS:
                _finish(job, "failed", utc_now())
            else:
                job.status = "pending"
                job.available_at = utc_now() + timedelta(seconds=60 * job.attempts)
        db.session.commit()
        current_app.logger.warning("Password reset email delivery failed; retry state recorded.")
        return "failed"
    finally:
        raw_token = None

    job = db.session.execute(
        select(PasswordResetMailRequest)
        .where(PasswordResetMailRequest.id == job_id)
        .with_for_update()
    ).scalar_one()
    if job.status == "processing":
        _finish(job, "complete", utc_now())
    db.session.commit()
    return "sent"


@click.command("mail-worker")
@click.option("--once", is_flag=True, help="Process one bounded batch, then exit.")
@click.option("--max-messages", default=20, type=click.IntRange(1, 100))
@click.option("--poll-seconds", default=5, type=click.IntRange(1, 30))
@with_appcontext
def mail_worker(once, max_messages, poll_seconds):
    """Deliver queued password reset email. Keep running in a separate terminal."""
    if not smtp_ready():
        raise click.ClickException("Cấu hình SMTP và FRONTEND_URL trước khi chạy mail-worker.")
    click.echo("Mail worker đã khởi động; nội dung email và token không được ghi log.")
    try:
        while True:
            processed = 0
            for _ in range(max_messages):
                try:
                    result = process_one_mail_request()
                except SQLAlchemyError:
                    db.session.rollback()
                    current_app.logger.error("Mail worker database operation failed.")
                    break
                if result is None:
                    break
                processed += 1
            if once:
                click.echo(f"Đã xử lý {processed} yêu cầu trong hàng đợi.")
                return
            time.sleep(poll_seconds)
    except KeyboardInterrupt:
        click.echo("Mail worker đã dừng.")


@click.command("password-reset-cleanup")
@with_appcontext
def password_reset_cleanup():
    """Clear expired queue addresses; remove reset records older than seven days."""
    now = utc_now()
    cutoff = now - timedelta(days=7)
    db.session.execute(
        update(PasswordResetMailRequest)
        .where(PasswordResetMailRequest.expires_at < now, PasswordResetMailRequest.email.is_not(None))
        .values(email=None, status="failed", completed_at=now)
    )
    token_count = PasswordResetToken.query.filter(PasswordResetToken.expires_at < cutoff).delete()
    request_count = PasswordResetMailRequest.query.filter(PasswordResetMailRequest.created_at < cutoff).delete()
    db.session.commit()
    click.echo(f"Đã dọn {token_count} token và {request_count} yêu cầu cũ.")


def register_mail_commands(app):
    app.cli.add_command(mail_worker)
    app.cli.add_command(password_reset_cleanup)