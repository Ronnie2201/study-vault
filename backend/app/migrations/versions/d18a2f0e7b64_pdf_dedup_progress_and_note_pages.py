"""Track shared PDF hashes, reader progress, and note page references.

Revision ID: d18a2f0e7b64
Revises: ab46c9e18320
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d18a2f0e7b64"
down_revision: str | Sequence[str] | None = "ab46c9e18320"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("library_pdfs", sa.Column("sha256", sa.String(length=64)))
    op.create_index("ix_library_pdfs_sha256", "library_pdfs", ["sha256"])
    op.add_column("notes", sa.Column("page_number", sa.Integer()))
    op.create_table(
        "pdf_reading_progress",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("library_pdf_id", sa.String(length=32)),
        sa.Column("personal_pdf_id", sa.Integer()),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(library_pdf_id IS NOT NULL AND personal_pdf_id IS NULL) OR "
            "(library_pdf_id IS NULL AND personal_pdf_id IS NOT NULL)",
            name="ck_pdf_reading_progress_one_pdf",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["library_pdf_id"], ["library_pdfs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["personal_pdf_id"], ["personal_pdfs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "library_pdf_id", name="uq_pdf_progress_user_library_pdf"
        ),
        sa.UniqueConstraint(
            "user_id", "personal_pdf_id", name="uq_pdf_progress_user_personal_pdf"
        ),
    )
    op.create_index(
        "ix_pdf_reading_progress_user_id", "pdf_reading_progress", ["user_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_pdf_reading_progress_user_id", table_name="pdf_reading_progress")
    op.drop_table("pdf_reading_progress")
    op.drop_column("notes", "page_number")
    op.drop_index("ix_library_pdfs_sha256", table_name="library_pdfs")
    op.drop_column("library_pdfs", "sha256")
