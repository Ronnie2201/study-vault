"""Add shared PDF links, private PDF inbox, and source-linked notes.

Revision ID: ab46c9e18320
Revises: 97a8c4d21b60
Create Date: 2026-12-24
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "ab46c9e18320"
down_revision: str | Sequence[str] | None = "97a8c4d21b60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "library_pdfs",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("relative_path", sa.String(length=1024), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("modified_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("relative_path"),
    )
    op.create_table(
        "library_pdf_subjects",
        sa.Column("library_pdf_id", sa.String(length=32), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["library_pdf_id"], ["library_pdfs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("library_pdf_id", "subject_id"),
    )
    op.create_table(
        "personal_pdfs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("suggested_subject_id", sa.Integer(), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("classification_confidence", sa.Float(), nullable=True),
        sa.Column("classification_reason", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["suggested_subject_id"], ["subjects.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key"),
        sa.UniqueConstraint("user_id", "sha256", name="uq_personal_pdf_user_sha256"),
    )
    op.create_index("ix_personal_pdfs_id", "personal_pdfs", ["id"])
    op.create_index("ix_personal_pdfs_user_id", "personal_pdfs", ["user_id"])
    op.create_index("ix_personal_pdfs_subject_id", "personal_pdfs", ["subject_id"])
    op.add_column("notes", sa.Column("library_pdf_id", sa.String(length=32)))
    op.add_column("notes", sa.Column("personal_pdf_id", sa.Integer()))
    op.create_index("ix_notes_library_pdf_id", "notes", ["library_pdf_id"])
    op.create_index("ix_notes_personal_pdf_id", "notes", ["personal_pdf_id"])
    op.create_foreign_key(
        "fk_notes_library_pdf_id_library_pdfs",
        "notes",
        "library_pdfs",
        ["library_pdf_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_notes_personal_pdf_id_personal_pdfs",
        "notes",
        "personal_pdfs",
        ["personal_pdf_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_notes_personal_pdf_id_personal_pdfs", "notes", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_notes_library_pdf_id_library_pdfs", "notes", type_="foreignkey"
    )
    op.drop_index("ix_notes_personal_pdf_id", table_name="notes")
    op.drop_index("ix_notes_library_pdf_id", table_name="notes")
    op.drop_column("notes", "personal_pdf_id")
    op.drop_column("notes", "library_pdf_id")
    op.drop_index("ix_personal_pdfs_subject_id", table_name="personal_pdfs")
    op.drop_index("ix_personal_pdfs_user_id", table_name="personal_pdfs")
    op.drop_index("ix_personal_pdfs_id", table_name="personal_pdfs")
    op.drop_table("personal_pdfs")
    op.drop_table("library_pdf_subjects")
    op.drop_table("library_pdfs")
