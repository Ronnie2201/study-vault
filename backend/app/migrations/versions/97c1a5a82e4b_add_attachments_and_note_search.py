"""Add file attachments and full-text note search.

Revision ID: 97c1a5a82e4b
Revises: ecc9babfa864
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "97c1a5a82e4b"
down_revision: str | Sequence[str] | None = "ecc9babfa864"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "attachments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=100), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index(op.f("ix_attachments_id"), "attachments", ["id"], unique=False)
    op.create_index(
        op.f("ix_attachments_subject_id"), "attachments", ["subject_id"], unique=False
    )
    op.create_index(
        "ix_notes_search_vector",
        "notes",
        [sa.text("to_tsvector('english', title || ' ' || content)")],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_notes_search_vector", table_name="notes")
    op.drop_index(op.f("ix_attachments_subject_id"), table_name="attachments")
    op.drop_index(op.f("ix_attachments_id"), table_name="attachments")
    op.drop_table("attachments")
