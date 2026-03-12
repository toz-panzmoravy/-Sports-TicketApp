"""add live_scores table for iFortuna live score

Revision ID: add_live_scores
Revises: remove_sofascore_columns
Create Date: 2026-03-11

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "add_live_scores"
down_revision: Union[str, None] = "remove_sofascore_columns"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "live_scores",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("score_home", sa.Integer(), nullable=True),
        sa.Column("score_away", sa.Integer(), nullable=True),
        sa.Column("match_time", sa.String(50), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("last_updated", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_live_scores_ticket_id", "live_scores", ["ticket_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_live_scores_ticket_id", table_name="live_scores")
    op.drop_table("live_scores")
