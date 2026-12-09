"""One-use password reset credentials and a durable, account-neutral mail queue."""

from backend.extensions import db
from backend.models.user import utc_now


class PasswordResetToken(db.Model):
    __tablename__ = "password_reset_tokens"

    # A stolen database must not yield a usable reset link.
    token_hash = db.Column(
        db.String(64),
        primary_key=True,
    )

    user_id = db.Column(
        db.BigInteger().with_variant(
            db.Integer,
            "sqlite",
        ),
        db.ForeignKey(
            "users.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    token_version = db.Column(
        db.Integer,
        nullable=False,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    used_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )


class PasswordResetMailRequest(db.Model):
    __tablename__ = "password_reset_mail_requests"

    id = db.Column(
        db.BigInteger().with_variant(
            db.Integer,
            "sqlite",
        ),
        primary_key=True,
    )

    # Every syntactically valid email is queued identically;
    # no public account lookup.
    # The worker clears this address after completion,
    # expiry or final failure.
    email = db.Column(
        db.String(254),
        nullable=True,
    )

    kind = db.Column(
        db.String(24),
        nullable=False,
        default="reset",
        server_default="reset",
    )

    status = db.Column(
        db.String(16),
        nullable=False,
        default="pending",
    )

    attempts = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    expires_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
    )

    available_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    claimed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    completed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        db.CheckConstraint(
            "kind IN ('reset', 'password_changed')",
            name="ck_password_reset_mail_kind",
        ),

        db.CheckConstraint(
            "status IN "
            "('pending', 'processing', 'complete', 'failed', 'cancelled')",
            name="ck_password_reset_mail_status",
        ),

        db.CheckConstraint(
            "attempts >= 0",
            name="ck_password_reset_mail_attempts",
        ),

        db.Index(
            "ix_password_reset_mail_ready",
            "status",
            "available_at",
        ),
    )