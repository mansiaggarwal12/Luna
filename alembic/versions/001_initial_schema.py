"""Initial database schema for LUNA Phase 2

Revision ID: 001_initial_schema
Revises: None
Create Date: 2026-09-20 12:25:00.000000 UTC

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Users Table
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 2. Cycles Table
    op.create_table(
        "cycles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("cycle_number", sa.Integer(), nullable=False),
        sa.Column("cycle_length", sa.Float(), nullable=False),
        sa.Column("ovulation_day", sa.Float(), nullable=True),
        sa.Column("menses_length", sa.Float(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "cycle_number", name="uq_cycles_user_cycle_number"),
        sa.CheckConstraint(
            "cycle_length >= 14.0 AND cycle_length <= 70.0",
            name="ck_cycles_cycle_length_bounds",
        ),
        sa.CheckConstraint(
            "ovulation_day IS NULL OR (ovulation_day >= 5.0 AND ovulation_day < cycle_length)",
            name="ck_cycles_ovulation_precedence",
        ),
        sa.CheckConstraint(
            "menses_length IS NULL OR (menses_length >= 1.0 AND menses_length <= 15.0)",
            name="ck_cycles_menses_bounds",
        ),
    )
    op.create_index(
        "ix_cycles_user_cycle_number",
        "cycles",
        ["user_id", "cycle_number"],
        unique=False,
    )
    op.create_index(
        op.f("ix_cycles_user_id"),
        "cycles",
        ["user_id"],
        unique=False,
    )

    # 3. Predictions Table
    op.create_table(
        "predictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("prediction_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cycle_point", sa.Float(), nullable=False),
        sa.Column("cycle_lower", sa.Float(), nullable=False),
        sa.Column("cycle_upper", sa.Float(), nullable=False),
        sa.Column("cycle_width", sa.Float(), nullable=False),
        sa.Column("cycle_confidence_level", sa.Float(), nullable=False),
        sa.Column("cycle_maturity_tier", sa.String(length=32), nullable=False),
        sa.Column("ovulation_point", sa.Float(), nullable=False),
        sa.Column("ovulation_lower", sa.Float(), nullable=False),
        sa.Column("ovulation_upper", sa.Float(), nullable=False),
        sa.Column("ovulation_width", sa.Float(), nullable=False),
        sa.Column("ovulation_confidence_level", sa.Float(), nullable=False),
        sa.Column("ovulation_is_fallback", sa.Boolean(), nullable=False),
        sa.Column("ovulation_maturity_tier", sa.String(length=32), nullable=False),
        sa.Column("joint_cycle_lower", sa.Float(), nullable=False),
        sa.Column("joint_cycle_upper", sa.Float(), nullable=False),
        sa.Column("joint_ovulation_lower", sa.Float(), nullable=False),
        sa.Column("joint_ovulation_upper", sa.Float(), nullable=False),
        sa.Column("joint_area", sa.Float(), nullable=False),
        sa.Column("joint_min_implied_luteal", sa.Float(), nullable=False),
        sa.Column("coherence_constraint_applied", sa.Boolean(), nullable=False),
        sa.Column("joint_confidence_level", sa.Float(), nullable=False),
        sa.Column("model_version", sa.String(length=128), nullable=False),
        sa.Column("calibration_version", sa.String(length=128), nullable=False),
        sa.Column("history_count", sa.Integer(), nullable=False),
        sa.Column("edo_history_count", sa.Integer(), nullable=False),
        sa.Column("is_cold_start", sa.Boolean(), nullable=False),
        sa.Column("disclaimer", sa.Text(), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_predictions_user_created_at",
        "predictions",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_predictions_user_id"),
        "predictions",
        ["user_id"],
        unique=False,
    )

    # 4. Prediction Feedback Table
    op.create_table(
        "prediction_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("prediction_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("actual_cycle_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("feedback_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actual_cycle_length", sa.Float(), nullable=True),
        sa.Column("actual_ovulation_day", sa.Float(), nullable=True),
        sa.Column("cycle_length_error", sa.Float(), nullable=True),
        sa.Column("ovulation_day_error", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["prediction_id"], ["predictions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actual_cycle_id"], ["cycles.id"], ondelete="SET NULL"),
    )
    op.create_index(
        op.f("ix_prediction_feedback_prediction_id"),
        "prediction_feedback",
        ["prediction_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_prediction_feedback_actual_cycle_id"),
        "prediction_feedback",
        ["actual_cycle_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("prediction_feedback")
    op.drop_table("predictions")
    op.drop_table("cycles")
    op.drop_table("users")
