from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class PDFReadingProgress(Base):
    __tablename__ = "pdf_reading_progress"
    __table_args__ = (
        CheckConstraint(
            "(library_pdf_id IS NOT NULL AND personal_pdf_id IS NULL) OR "
            "(library_pdf_id IS NULL AND personal_pdf_id IS NOT NULL)",
            name="ck_pdf_reading_progress_one_pdf",
        ),
        UniqueConstraint(
            "user_id", "library_pdf_id", name="uq_pdf_progress_user_library_pdf"
        ),
        UniqueConstraint(
            "user_id", "personal_pdf_id", name="uq_pdf_progress_user_personal_pdf"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    library_pdf_id: Mapped[str | None] = mapped_column(
        ForeignKey("library_pdfs.id", ondelete="CASCADE")
    )
    personal_pdf_id: Mapped[int | None] = mapped_column(
        ForeignKey("personal_pdfs.id", ondelete="CASCADE")
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
