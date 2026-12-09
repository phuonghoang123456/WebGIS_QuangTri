"""Server-owned evidence snapshots. Clients cannot replace scientific results."""

import uuid

from backend.extensions import db
from backend.models.user import utc_now


class Comparison(db.Model):
    __tablename__ = "comparisons"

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
        nullable=False,
        index=True,
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        index=True,
    )

    result = db.Column(
        db.JSON,
        nullable=False,
    )

    reference_result = db.Column(db.JSON)

    assessment = db.Column(db.JSON)

    evidence_version = db.Column(
        db.Integer,
        nullable=False,
        default=1,
        server_default="1",
    )

    ai_started_at = db.Column(
        db.DateTime(timezone=True),
    )

    ai_request_id = db.Column(
        db.String(36),
    )


class UsageEvent(db.Model):
    __tablename__ = "usage_events"

    id = db.Column(
        db.BigInteger().with_variant(
            db.Integer,
            "sqlite",
        ),
        primary_key=True,
    )

    user_id = db.Column(
        db.BigInteger().with_variant(
            db.Integer,
            "sqlite",
        ),
        db.ForeignKey(
            "users.id",
            ondelete="SET NULL",
        ),
        index=True,
    )

    kind = db.Column(
        db.String(20),
        nullable=False,
    )

    analysis_type = db.Column(
        db.String(20),
        nullable=False,
    )

    details = db.Column(
        db.String(500),
        nullable=False,
        default="",
        server_default="",
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    __table_args__ = (
        db.CheckConstraint(
            "kind IN ('analysis', 'csv_export')",
            name="usage_events_kind_check",
        ),

        db.CheckConstraint(
            "analysis_type IN "
            "('ndvi', 'lst', 'tvdi', 'climate', 'comparison')",
            name="usage_events_analysis_type_check",
        ),
    )