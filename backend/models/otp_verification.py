
import uuid

from backend.extensions import db
from backend.models.user import utc_now


class OTPVerification(db.Model):
    """
    Manage Gmail OTP verification.

    OTP codes must never be stored as plaintext.
    """

    __tablename__ = "otp_verifications"

    # =====================================
    # IDENTIFICATION
    # =====================================

    id = db.Column(
        db.String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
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
        nullable=True,
        index=True,
    )

    email = db.Column(
        db.String(254),
        nullable=False,
        index=True,
    )

    purpose = db.Column(
        db.String(32),
        nullable=False,
    )

    # =====================================
    # OTP SECURITY
    # =====================================

    code_hash = db.Column(
        db.String(64),
        nullable=False,
    )

    attempts = db.Column(
        db.Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    max_attempts = db.Column(
        db.Integer,
        nullable=False,
        default=5,
        server_default="5",
    )

    token_version = db.Column(
        db.Integer,
        nullable=True,
    )

    # =====================================
    # TIMESTAMPS
    # =====================================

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

    sent_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    consumed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    invalidated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True,
    )

    # =====================================
    # DATABASE CONSTRAINTS
    # =====================================

    __table_args__ = (

        db.CheckConstraint(
            "purpose IN ('register', 'password_reset')",
            name="ck_otp_purpose",
        ),

        db.CheckConstraint(
            "attempts >= 0",
            name="ck_otp_attempts",
        ),

        db.CheckConstraint(
            "max_attempts > 0",
            name="ck_otp_max_attempts",
        ),

        db.CheckConstraint(
            "attempts <= max_attempts",
            name="ck_otp_attempt_limit",
        ),

        db.CheckConstraint(
            "expires_at > created_at",
            name="ck_otp_expiration",
        ),

        db.CheckConstraint(
            "purpose <> 'password_reset' OR "
            "(user_id IS NOT NULL AND "
            "token_version IS NOT NULL)",
            name="ck_otp_reset_user",
        ),

        db.Index(
            "ix_otp_email_purpose_created",
            "email",
            "purpose",
            "created_at",
        ),

        db.Index(
            "uq_otp_active_email_purpose",
            "email",
            "purpose",
            unique=True,

            postgresql_where=db.text(
                "consumed_at IS NULL "
                "AND invalidated_at IS NULL"
            ),

            sqlite_where=db.text(
                "consumed_at IS NULL "
                "AND invalidated_at IS NULL"
            ),
        ),
    )

    # =====================================
    # OTP STATUS
    # =====================================

    @property
    def is_expired(self):
        return utc_now() >= self.expires_at

    @property
    def is_consumed(self):
        return self.consumed_at is not None

    @property
    def is_invalidated(self):
        return self.invalidated_at is not None

    @property
    def is_locked(self):
        return self.attempts >= self.max_attempts

    @property
    def is_valid(self):
        return (
            self.sent_at is not None
            and not self.is_expired
            and not self.is_consumed
            and not self.is_invalidated
            and not self.is_locked
        )

    # =====================================
    # OTP MANAGEMENT
    # =====================================

    def mark_sent(self):
        self.sent_at = utc_now()

    def invalidate(self):
        if self.invalidated_at is None:
            self.invalidated_at = utc_now()

    def __repr__(self):
        return (
            f"<OTPVerification "
            f"id={self.id} "
            f"purpose={self.purpose}>"
        )
