"""Add period_logs table for calendar-first period date persistence

Revision ID: 005_add_period_logs_table
Revises: 004_add_refresh_tokens_table
Create Date: 2026-11-30 10:00:00.000000 UTC

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic (max 32 chars).
revision: str = "005_add_period_logs_table"
down_revision: Union[str, None] = "004_add_refresh_tokens_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "period_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("completed_cycle_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cycles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("notes", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("end_date >= start_date", name="ck_period_logs_date_order"),
    )
    op.create_index("ix_period_logs_user_id", "period_logs", ["user_id"], unique=False)
    op.create_index("ix_period_logs_user_start", "period_logs", ["user_id", "start_date"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_period_logs_user_start", table_name="period_logs")
    op.drop_index("ix_period_logs_user_id", table_name="period_logs")
    op.drop_table("period_logs")
