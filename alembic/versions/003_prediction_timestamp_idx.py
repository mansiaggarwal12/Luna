"""Add prediction timestamp index for LUNA Phase 10

Revision ID: 003_prediction_timestamp_idx
Revises: 002_add_auth_fields_to_users
Create Date: 2026-09-20 14:00:00.000000 UTC

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic (max 32 chars).
revision: str = "003_prediction_timestamp_idx"
down_revision: Union[str, None] = "002_add_auth_fields_to_users"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_predictions_user_prediction_timestamp",
        "predictions",
        ["user_id", "prediction_timestamp"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_predictions_user_prediction_timestamp", table_name="predictions")
