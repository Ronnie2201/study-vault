"""Add study profile preferences to users.

Revision ID: 97a8c4d21b60
Revises: c4db2e16a681
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "97a8c4d21b60"
down_revision: str | Sequence[str] | None = "c4db2e16a681"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "fields_of_study",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )
    op.add_column("users", sa.Column("study_level", sa.String(length=20)))
    op.add_column("users", sa.Column("study_year", sa.Integer()))
    op.add_column("users", sa.Column("institution", sa.String(length=150)))
    op.add_column(
        "users",
        sa.Column(
            "interests",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "interests")
    op.drop_column("users", "institution")
    op.drop_column("users", "study_year")
    op.drop_column("users", "study_level")
    op.drop_column("users", "fields_of_study")
